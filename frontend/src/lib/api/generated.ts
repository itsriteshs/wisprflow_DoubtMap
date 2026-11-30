import { isRecord, requestApi } from "./client";
import { isApprovedGraph, type ApprovedGraph } from "./sessions";

export type GeneratedDraft = {
  topic_id: string;
  revision: string;
  provider: string;
  lesson: {
    title: string;
    description: string;
    duration_seconds: number | null;
    expected_size: number | null;
    objectives: string[];
    concepts: { id: string; label: string; initial: string; probe: string; reassessment: string; rubric: string;
      correction: string; misconception: string; example: string; prerequisite_evidence: string | null }[];
  };
  preview: ApprovedGraph;
};

function isGenerated(value: unknown): value is GeneratedDraft {
  return isRecord(value) && typeof value.topic_id === "string" && typeof value.revision === "string"
    && /^[0-9a-f]{64}$/.test(value.revision) && typeof value.provider === "string" && isRecord(value.lesson)
    && typeof value.lesson.title === "string" && typeof value.lesson.description === "string"
    && (value.lesson.duration_seconds === null || typeof value.lesson.duration_seconds === "number")
    && (value.lesson.expected_size === null || typeof value.lesson.expected_size === "number")
    && Array.isArray(value.lesson.objectives) && value.lesson.objectives.every((item: unknown) => typeof item === "string")
    && Array.isArray(value.lesson.concepts) && value.lesson.concepts.every((item: unknown) => isRecord(item)
      && ["id", "label", "initial", "probe", "reassessment", "rubric", "correction", "misconception", "example"]
        .every((key) => typeof item[key] === "string")
      && (item.prerequisite_evidence === null || typeof item.prerequisite_evidence === "string"))
    && isApprovedGraph(value.preview);
}

export function generateDraft(notes: string, token: string, invite: string) {
  return requestApi("teacher/generated-drafts", isGenerated, {
    method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}`, "X-Voice-Invite": invite },
    body: JSON.stringify({ notes, share_with_provider: true }), signal: AbortSignal.timeout(27_000),
  });
}

export function saveDraft(draft: GeneratedDraft, lesson: unknown, token: string) {
  return requestApi(`teacher/generated-drafts/${draft.topic_id}`, isGenerated, {
    method: "PUT", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify({ revision: draft.revision, lesson }),
  });
}

export function previewDraft(topic: string, objectives: string[], token: string) {
  const query = new URLSearchParams();
  for (const objective of objectives) query.append("objective_ids", objective);
  return requestApi(`teacher/generated-drafts/${topic}?${query}`, isGenerated, {
    headers: { Authorization: `Bearer ${token}` },
  });
}
