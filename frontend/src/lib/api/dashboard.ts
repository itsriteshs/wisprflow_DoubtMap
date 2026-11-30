import { isRecord, requestApi } from "./client";
import { isRound, type RoundState } from "./sessions";

export type ConceptStats = {
  concept_id: string;
  label: string;
  explanation: string;
  status: string;
  assigned_unique: number;
  assessed_unique: number;
  understood: number;
  partial?: number;
  eligible?: number;
  misconception: number;
  insufficient: number;
  pending: number;
  processing: number;
  failed: number;
  skipped: number;
  expired: number;
  untested: number;
  misconception_rate: number | null;
  prerequisite_support: number;
};

type Cluster = {
  concept_id: string;
  misconception_id: string;
  description: string;
  count: number;
  classified_denominator: number;
  evidence_strength: "LIMITED" | "SUPPORTED";
  paraphrase: string | null;
};

export type Recommendation = {
  intervention_id: string;
  concept_ids: string[];
  explanation: string;
  steps: string[];
  estimated_minutes: number;
  affected_count: number;
  downstream_count: number;
  score: number;
  analogy: string | null;
  demonstration: string | null;
  reassessment_concept_ids: string[];
};

type Allocation = {
  concept_id: string;
  reason_code: string;
  reason: string;
  count: number;
  pending: number;
  classified: number;
};

export type Dashboard = {
  state: RoundState & {
    submitted_count: number;
    classified_participant_count: number;
    pending_count: number;
    concepts_with_evidence: number;
    supported_clusters: number;
    cluster_count: number;
    submitted_attempt_count: number;
    processing_count: number;
    failed_count: number;
    finalizing: boolean;
    reflection_count: number;
    reflections_with_evidence: number;
    provider_mode: "FULL" | "KEYLESS" | "DEGRADED";
  };
  concepts: ConceptStats[];
  clusters: Cluster[];
  recommendations: Recommendation[];
  allocation_summary: Allocation[];
  narrative?: string[];
  report_status?: "LIVE" | "FINALIZING" | "READY" | "READY_WITH_LIMITATIONS";
  evidence_matrix?: Record<string, string>[];
  review_plan?: Recommendation[];
  synthesis_note?: string | null;
};

export type InterventionPlan = {
  minutes: number;
  recommendations: Recommendation[];
  steps: Recommendation[];
  planned_minutes: number;
  reassessment_minutes: number;
  message: string;
};

export type TeachingSummary = {
  status: "READY" | "LIMITED";
  revision: string | null;
  opening: string | null;
  actions: Recommendation[];
};

function isTeachingSummary(value: unknown): value is TeachingSummary {
  return isRecord(value) && (value.status === "READY" || value.status === "LIMITED")
    && nullableText(value.revision) && nullableText(value.opening)
    && Array.isArray(value.actions) && value.actions.every(isRecommendation);
}

const natural = (value: unknown) => typeof value === "number" && Number.isInteger(value) && value >= 0;
const strings = (value: unknown) => Array.isArray(value) && value.every((item) => typeof item === "string");
const words = (value: Record<string, unknown>, keys: string[]) => keys.every((key) => typeof value[key] === "string");
const counts = (value: Record<string, unknown>, keys: string[]) => keys.every((key) => natural(value[key]));
const nullableText = (value: unknown) => value === null || typeof value === "string";

function isConcept(value: unknown): value is ConceptStats {
  return isRecord(value) && words(value, ["concept_id", "label", "explanation", "status"])
    && ["partial", "eligible"].every((key) => value[key] === undefined || natural(value[key]))
    && counts(value, ["assigned_unique", "assessed_unique", "understood", "misconception", "insufficient", "pending",
      "processing", "failed", "skipped", "expired", "untested", "prerequisite_support"])
    && (value.misconception_rate === null || (typeof value.misconception_rate === "number"
      && value.misconception_rate >= 0 && value.misconception_rate <= 1));
}

function isCluster(value: unknown): value is Cluster {
  return isRecord(value) && words(value, ["concept_id", "misconception_id", "description"])
    && counts(value, ["count", "classified_denominator"])
    && (value.evidence_strength === "LIMITED" || value.evidence_strength === "SUPPORTED") && nullableText(value.paraphrase);
}

function isRecommendation(value: unknown): value is Recommendation {
  return isRecord(value) && words(value, ["intervention_id", "explanation"])
    && strings(value.concept_ids) && strings(value.steps)
    && counts(value, ["estimated_minutes", "affected_count", "downstream_count"])
    && typeof value.score === "number" && Number.isFinite(value.score)
    && nullableText(value.analogy) && nullableText(value.demonstration) && strings(value.reassessment_concept_ids);
}

function isAllocation(value: unknown): value is Allocation {
  return isRecord(value) && words(value, ["concept_id", "reason_code", "reason"])
    && counts(value, ["count", "pending", "classified"]);
}

function isDashboard(value: unknown): value is Dashboard {
  if (!isRecord(value) || !isRecord(value.state)) return false;
  return counts(value.state, ["submitted_count", "classified_participant_count", "pending_count", "concepts_with_evidence",
    "supported_clusters", "cluster_count", "submitted_attempt_count", "processing_count", "failed_count",
    "reflection_count", "reflections_with_evidence"])
    && typeof value.state.finalizing === "boolean"
    && ["FULL", "KEYLESS", "DEGRADED"].some((mode) => isRecord(value.state) && value.state.provider_mode === mode)
    && isRound(value.state)
    && (value.narrative === undefined || strings(value.narrative))
    && (value.report_status === undefined || ["LIVE", "FINALIZING", "READY", "READY_WITH_LIMITATIONS"].some((status) => value.report_status === status))
    && (value.evidence_matrix === undefined || (Array.isArray(value.evidence_matrix) && value.evidence_matrix.every(
      (item: unknown) => isRecord(item) && Object.values(item).every((cell) => typeof cell === "string"))))
    && (value.review_plan === undefined || (Array.isArray(value.review_plan) && value.review_plan.every(isRecommendation)))
    && (value.synthesis_note === undefined || nullableText(value.synthesis_note))
    && Array.isArray(value.concepts) && value.concepts.every(isConcept)
    && Array.isArray(value.clusters) && value.clusters.every(isCluster)
    && Array.isArray(value.recommendations) && value.recommendations.every(isRecommendation)
    && Array.isArray(value.allocation_summary) && value.allocation_summary.every(isAllocation);
}

function isPlan(value: unknown): value is InterventionPlan {
  return isRecord(value) && counts(value, ["minutes", "planned_minutes", "reassessment_minutes"])
    && typeof value.message === "string" && Array.isArray(value.steps) && value.steps.every(isRecommendation)
    && Array.isArray(value.recommendations) && value.recommendations.every(isRecommendation);
}

type ConceptComparison = {
  concept_id: string;
  matched_classified: number;
  before_understood: number;
  after_understood: number;
  before_misconception: number;
  after_misconception: number;
  before_only_classified: number;
  after_only_classified: number;
  insufficient_excluded: number;
  delta_percentage_points: number | null;
  transitions: { u_u: number; u_m: number; m_u: number; m_m: number };
};

export type Comparison = {
  initial_round_id: string;
  reassessment_round_id: string;
  finalized: boolean;
  participation: { initial_joined: number; reassessment_joined: number; returning_joined: number; new_joined: number };
  comparison: ConceptComparison[];
};

function isComparison(value: unknown): value is Comparison {
  return isRecord(value) && words(value, ["initial_round_id", "reassessment_round_id"])
    && typeof value.finalized === "boolean" && isRecord(value.participation)
    && counts(value.participation, ["initial_joined", "reassessment_joined", "returning_joined", "new_joined"])
    && Array.isArray(value.comparison) && value.comparison.every((item) => isRecord(item)
      && typeof item.concept_id === "string"
      && counts(item, ["matched_classified", "before_understood", "after_understood", "before_misconception",
        "after_misconception", "before_only_classified", "after_only_classified", "insufficient_excluded"])
      && isRecord(item.transitions) && counts(item.transitions, ["u_u", "u_m", "m_u", "m_m"])
      && (item.delta_percentage_points === null || (typeof item.delta_percentage_points === "number"
        && Math.abs(item.delta_percentage_points) <= 100)));
}

export const dashboardApi = {
  get: (code: string, round: string, token: string, signal: AbortSignal) =>
    requestApi(`sessions/${code}/rounds/${round}/dashboard`, isDashboard,
      { headers: { Authorization: `Bearer ${token}` }, signal }),
  comparison: (code: string, round: string, token: string, signal: AbortSignal) =>
    requestApi(`sessions/${code}/rounds/${round}/comparison`, isComparison,
      { headers: { Authorization: `Bearer ${token}` }, signal }),
  plan: (code: string, round: string, token: string, minutes: number, concept?: string) =>
    requestApi(`sessions/${code}/rounds/${round}/intervention${concept ? `?concept_id=${encodeURIComponent(concept)}` : ""}`,
      isPlan, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ minutes }) }),
  synthesis: (code: string, round: string, token: string, minutes: number) =>
    requestApi(`sessions/${code}/rounds/${round}/intervention/synthesis`, isTeachingSummary, {
      method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ minutes }), signal: AbortSignal.timeout(27_000),
    }),
};
