import { isPositiveInteger, isRecord, isTopics, requestApi, type TopicSummary } from "./client";

export const languages = {
  en: "English", hi: "Hindi", ta: "Tamil", hinglish: "Hinglish", tanglish: "Tanglish",
} as const;
export type Language = keyof typeof languages;

export type ApprovedGraph = TopicSummary & {
  objective_ids: string[];
  questions?: string[];
  question_bank?: { id: string; concept_id: string; kind: "INITIAL" | "FOLLOWUP" | "REASSESS";
    text: string; languages: string[] }[];
  edges: { from: string; to: string }[];
};

export type StudentRoundState = {
  round_id: string;
  number: number;
  kind: "INITIAL" | "REASSESS";
  status: "LOBBY" | "ACTIVE" | "COMPLETE";
  started_at: string | null;
  deadline_at: string | null;
  completed_at: string | null;
  server_now: string;
  duration_seconds: number;
  focus_concept_ids: string[];
  version: number;
};

export type RoundState = StudentRoundState & {
  joined_count: number;
  completed_count: number;
  expected_size: number | null;
};

export const thresholds = [4, 8, 16, 32] as const;
export type Threshold = typeof thresholds[number];
export type SimulationConfig = { threshold: Threshold; show_misconception: boolean };
export type TeacherSession = {
  code: string;
  round_state: RoundState;
  approved_graph: ApprovedGraph;
  simulation: SimulationConfig | null;
  parent_round_id: string | null;
};
export type JoinedSession = { participant_id: string; round_state: StudentRoundState };
export type StudentSession = JoinedSession & {
  language: Language; topic_title: string; is_round_member: boolean; previous_round_id?: string | null;
};
export type CreateSession = {
  teacher_token: string;
  topic_id: string;
  objective_ids: string[];
  duration_seconds: number;
  expected_size?: number;
  draft_revision?: string;
  mode?: "QUICK" | "BALANCED" | "OPEN";
  final_reflection?: boolean;
};

export const sessionCode = /^[A-Z0-9]{8}$/;

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

export function isApprovedGraph(value: unknown): value is ApprovedGraph {
  return isRecord(value) && isTopics([value]) && isStringArray(value.objective_ids)
    && (value.questions === undefined || isStringArray(value.questions))
    && (value.question_bank === undefined || (Array.isArray(value.question_bank)
      && value.question_bank.every((item: unknown) => isRecord(item) && typeof item.id === "string"
        && typeof item.concept_id === "string" && typeof item.text === "string"
        && ["INITIAL", "FOLLOWUP", "REASSESS"].some((kind) => item.kind === kind) && isStringArray(item.languages))))
    && Array.isArray(value.edges)
    && value.edges.every((edge: unknown) =>
      isRecord(edge) && typeof edge.from === "string" && typeof edge.to === "string"
    );
}

function isDate(value: unknown): value is string {
  return typeof value === "string" && Number.isFinite(Date.parse(value));
}

function isStudentRound(value: unknown): value is StudentRoundState {
  return isRecord(value) && typeof value.round_id === "string"
    && (value.kind === "INITIAL" || value.kind === "REASSESS")
    && (value.status === "LOBBY" || value.status === "ACTIVE" || value.status === "COMPLETE")
    && (value.started_at === null || isDate(value.started_at))
    && (value.deadline_at === null || isDate(value.deadline_at))
    && (value.completed_at === null || isDate(value.completed_at))
    && isDate(value.server_now) && isStringArray(value.focus_concept_ids)
    && isPositiveInteger(value.number) && isPositiveInteger(value.version)
    && isPositiveInteger(value.duration_seconds) && value.duration_seconds >= 30 && value.duration_seconds <= 300;
}

function isCount(value: unknown): boolean {
  return typeof value === "number" && Number.isInteger(value) && value >= 0;
}

export function isRound(value: unknown): value is RoundState {
  return isRecord(value) && isCount(value.joined_count) && isCount(value.completed_count)
    && (value.expected_size === null || isPositiveInteger(value.expected_size)) && isStudentRound(value);
}

function isSimulation(value: unknown): value is SimulationConfig {
  return isRecord(value) && thresholds.some((threshold) => value.threshold === threshold)
    && typeof value.show_misconception === "boolean";
}

function isTeacherSession(value: unknown): value is TeacherSession {
  return isRecord(value) && typeof value.code === "string" && sessionCode.test(value.code)
    && isRound(value.round_state) && isApprovedGraph(value.approved_graph)
    && (value.simulation === null || isSimulation(value.simulation))
    && (value.parent_round_id === null || typeof value.parent_round_id === "string");
}

function isJoinedSession(value: unknown): value is JoinedSession {
  return isRecord(value) && typeof value.participant_id === "string" && isStudentRound(value.round_state);
}

function isStudentSession(value: unknown): value is StudentSession {
  return isRecord(value) && typeof value.language === "string" && Object.hasOwn(languages, value.language)
    && typeof value.topic_title === "string" && typeof value.is_round_member === "boolean"
    && (value.previous_round_id == null || typeof value.previous_round_id === "string") && isJoinedSession(value);
}

function authorize(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

function post(body: object, token?: string): RequestInit {
  const headers = new Headers(token ? authorize(token) : undefined);
  headers.set("Content-Type", "application/json");
  return { method: "POST", headers, body: JSON.stringify(body) };
}

export const sessionsApi = {
  preview: (topic: string, objectives: string[], signal?: AbortSignal) => {
    const query = new URLSearchParams();
    for (const objective of objectives) query.append("objective_ids", objective);
    return requestApi(`topics/${encodeURIComponent(topic)}/preview?${query}`, isApprovedGraph, { signal });
  },
  create: (body: CreateSession) => requestApi("sessions", isTeacherSession, post(body)),
  join: (code: string, token: string, language: Language) =>
    requestApi(`sessions/${code}/join`, isJoinedSession, post({ participant_token: token, language, consent: true })),
  teacher: (code: string, token: string, signal: AbortSignal) =>
    requestApi(`sessions/${code}/teacher/state`, isTeacherSession, { signal, headers: authorize(token) }),
  student: (code: string, token: string, signal: AbortSignal) =>
    requestApi(`sessions/${code}/student/state`, isStudentSession, { signal, headers: authorize(token) }),
  changeRound: (code: string, round: string, token: string, action: "start" | "end") =>
    requestApi(`sessions/${code}/rounds/${round}/${action}`, isRound, post({}, token)),
  simulation: (code: string, token: string, patch: Partial<SimulationConfig>) =>
    requestApi(`sessions/${code}/simulation`, isSimulation, { ...post(patch, token), method: "PATCH" }),
  reassess: (code: string, round: string, token: string,
    body: { operation_id: string; concept_ids: string[]; duration_seconds: number }) =>
    requestApi(`sessions/${code}/rounds/${round}/reassess`, isRound, post(body, token)),
  delete: (code: string, token: string) =>
    requestApi(`sessions/${code}`, (value): value is undefined => value === undefined, {
      method: "DELETE", headers: authorize(token),
    }),
};
