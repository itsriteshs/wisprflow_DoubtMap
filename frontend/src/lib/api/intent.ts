import { isRecord, requestApi } from "./client";
import { thresholds, type Language, type Threshold } from "./sessions";

const actions = ["CREATE_DRAFT", "MODIFY_DRAFT", "CONFIRM_DRAFT", "START_ROUND", "REQUEST_INTERVENTION", "OPEN_SIMULATION", "UPDATE_SIMULATION", "START_REASSESSMENT", "CLARIFY", "UNSUPPORTED"] as const;

export type DraftContext = {
  topic_id: string | null;
  concept_ids: string[];
  duration_seconds: number | null;
  expected_size?: number | null;
};

export type TeacherIntent = DraftContext & {
  action: typeof actions[number];
  minutes: number | null;
  threshold: Threshold | null;
  show_misconception: boolean | null;
  message: string;
  method?: "BASIC" | "LLM";
};

export function isTeacherIntent(value: unknown): value is TeacherIntent {
  return isRecord(value) && actions.some((action) => value.action === action)
    && (value.topic_id === null || typeof value.topic_id === "string")
    && Array.isArray(value.concept_ids) && value.concept_ids.every((id: unknown) => typeof id === "string")
    && (value.duration_seconds === null || (
      typeof value.duration_seconds === "number" && Number.isInteger(value.duration_seconds)
      && value.duration_seconds >= 30 && value.duration_seconds <= 300
    ))
    && (value.expected_size === undefined || value.expected_size === null || (
      typeof value.expected_size === "number" && Number.isInteger(value.expected_size)
      && value.expected_size >= 1 && value.expected_size <= 1000
    ))
    && (value.action === "REQUEST_INTERVENTION"
      ? typeof value.minutes === "number" && Number.isInteger(value.minutes) && value.minutes >= 1 && value.minutes <= 15
      : value.minutes === null)
    && (value.action === "UPDATE_SIMULATION"
      ? (value.threshold === null || thresholds.some((threshold) => value.threshold === threshold))
        && (value.show_misconception === null || typeof value.show_misconception === "boolean")
        && (value.threshold !== null || value.show_misconception !== null)
      : value.threshold === null && value.show_misconception === null)
    && typeof value.message === "string"
    && (value.method === undefined || value.method === "BASIC" || value.method === "LLM");
}

export function interpretCommand(
  body: { transcript: string; draft?: DraftContext; code?: string; language?: Language },
  invite: string, token?: string,
) {
  const headers = new Headers({ "Content-Type": "application/json" });
  if (invite) headers.set("X-Voice-Invite", invite);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return requestApi("teacher/intent", isTeacherIntent, {
    method: "POST", headers, body: JSON.stringify(body), signal: AbortSignal.timeout(27_000),
  });
}
