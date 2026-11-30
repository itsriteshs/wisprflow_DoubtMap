import { isRecord, requestApi } from "./client";
import type { Language } from "./sessions";
const supportedLanguages = ["en", "hi", "ta", "hinglish", "tanglish"];

export type Assignment = {
  assignment_id: string;
  concept_id: string;
  question_id: string;
  question_text: string;
  followup_count: number;
  turn_index: number;
  status: "ASSIGNED" | "PROCESSING" | "FOLLOWUP";
  deadline_at: string;
  server_now: string;
  language: Language;
  question_language?: Language | null;
};

export type ConfirmedAnswer = {
  attempt_id: string;
  turn_index: number;
  transcript: string;
  input_mode: "VOICE" | "TEXT";
  transcript_status: "CONFIRMED" | "EDITED";
  basic_checking?: boolean;
  allow_gemini?: boolean;
};

type Next = { assignment: Assignment | null; state: Assignment["status"] | "COMPLETE" | "LOBBY" | "REFLECTION"; reason?: string | null };
type Receipt = { assignment?: Assignment; state: "FOLLOWUP" | "COMPLETE" | "PROCESSING" | "FAILED";
  message: string; participant_complete?: boolean };
export const recapLabels = {
  UNDERSTOOD: "Demonstrated understanding", MISCONCEPTION: "Worth revisiting",
  PARTIALLY_UNDERSTOOD: "Partial understanding",
  INSUFFICIENT: "More evidence needed", UNTESTED: "Not tested", FAILED: "Response could not be checked",
  SKIPPED: "Skipped", EXPIRED: "Time ended",
} as const;
export type Recap = { status: "WAITING" | "FINALIZING" | "READY"; concepts: {
  concept_id: string; label: string; status: keyof typeof recapLabels; explanation: string | null; example: string | null;
  demonstrated?: string | null; missing?: string | null; excerpt?: string | null; tentative?: boolean; next_step?: string | null;
}[]; answered_questions?: number; reflection_answered?: boolean; unresolved_checks?: number };

function isRecap(value: unknown): value is Recap {
  return isRecord(value) && ["WAITING", "FINALIZING", "READY"].some((status) => value.status === status)
    && ["answered_questions", "unresolved_checks"].every((key) => value[key] === undefined || (
      typeof value[key] === "number" && Number.isInteger(value[key]) && Number(value[key]) >= 0
    ))
    && (value.reflection_answered === undefined || typeof value.reflection_answered === "boolean")
    && Array.isArray(value.concepts) && value.concepts.every((item: unknown) => isRecord(item)
      && typeof item.concept_id === "string" && typeof item.label === "string"
      && typeof item.status === "string" && Object.hasOwn(recapLabels, item.status)
      && (item.explanation === null || typeof item.explanation === "string")
      && (item.example === null || typeof item.example === "string")
      && ["demonstrated", "missing", "excerpt", "next_step"].every((key) => item[key] == null || typeof item[key] === "string")
      && (item.tentative === undefined || typeof item.tentative === "boolean"));
}

function isAssignment(value: unknown): value is Assignment {
  return isRecord(value) && typeof value.assignment_id === "string" && typeof value.concept_id === "string"
    && typeof value.question_id === "string" && typeof value.question_text === "string"
    && typeof value.deadline_at === "string" && typeof value.server_now === "string"
    && (value.status === "ASSIGNED" || value.status === "PROCESSING" || value.status === "FOLLOWUP")
    && typeof value.language === "string" && supportedLanguages.includes(value.language)
    && (value.question_language == null || supportedLanguages.includes(String(value.question_language)))
    && [0, 1, 2].some((turn) => value.followup_count === turn && value.turn_index === turn);
}

function isNext(value: unknown): value is Next {
  return isRecord(value) && ((value.state === "COMPLETE" || value.state === "LOBBY" || value.state === "REFLECTION") ? value.assignment === null
    : isAssignment(value.assignment) && value.state === value.assignment.status);
}

function isReceipt(value: unknown): value is Receipt {
  return isRecord(value) && typeof value.message === "string" && (
    value.state === "FOLLOWUP" ? isAssignment(value.assignment) && value.assignment.status === "FOLLOWUP"
      : (value.state === "COMPLETE" || value.state === "PROCESSING" || value.state === "FAILED") && value.assignment === undefined
  );
}

export function classroomConversation(code: string, round: string, token: string) {
  const base = `sessions/${code}/rounds/${round}`;
  const post = (body: object, signal: AbortSignal, invite?: string, queued = false): RequestInit => ({
    method: "POST",
    headers: {
      "Content-Type": "application/json", Authorization: `Bearer ${token}`,
      ...(invite ? { "X-Voice-Invite": invite } : {}),
      ...(queued ? { Prefer: "respond-async" } : {}),
    },
    body: JSON.stringify(body),
    signal: AbortSignal.any([signal, AbortSignal.timeout(27_000)]),
  });
  return {
    next: (signal: AbortSignal) => requestApi(`${base}/next`, isNext, post({}, signal)),
    answer: (id: string, body: ConfirmedAnswer, invite: string, signal: AbortSignal) =>
      requestApi(`${base}/assignments/${id}/answer`, isReceipt, post(body, signal, invite, true)),
    receipt: (assignment: string, attempt: string, signal: AbortSignal) =>
      requestApi(`${base}/assignments/${assignment}/attempts/${attempt}`, isReceipt, {
        headers: { Authorization: `Bearer ${token}` }, signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]),
      }),
    recap: (signal: AbortSignal) => requestApi(`${base}/student/recap`, isRecap, {
      headers: { Authorization: `Bearer ${token}` }, signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]),
    }),
    reflection: (body: { submission_id: string; transcript: string; allow_gemini?: boolean } | null, signal: AbortSignal, invite?: string) =>
      requestApi(`${base}/reflection${body ? "" : "/skip"}`,
        (value): value is { saved: boolean } => isRecord(value) && typeof value.saved === "boolean",
        post(body ?? {}, signal, invite)),
    skip: (id: string, signal: AbortSignal) =>
      requestApi(`${base}/assignments/${id}/skip`, isReceipt, post({}, signal)),
  };
}
