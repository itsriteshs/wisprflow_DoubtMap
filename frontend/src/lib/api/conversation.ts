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
};

type Next = { assignment: Assignment | null; state: Assignment["status"] | "COMPLETE" | "LOBBY"; reason?: string | null };
type Receipt = { assignment?: Assignment; state: "FOLLOWUP" | "COMPLETE" | "PROCESSING"; message: string };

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
  return isRecord(value) && ((value.state === "COMPLETE" || value.state === "LOBBY") ? value.assignment === null
    : isAssignment(value.assignment) && value.state === value.assignment.status);
}

function isReceipt(value: unknown): value is Receipt {
  return isRecord(value) && typeof value.message === "string" && (
    value.state === "FOLLOWUP" ? isAssignment(value.assignment) && value.assignment.status === "FOLLOWUP"
      : (value.state === "COMPLETE" || value.state === "PROCESSING") && value.assignment === undefined
  );
}

export function classroomConversation(code: string, round: string, token: string) {
  const base = `sessions/${code}/rounds/${round}`;
  const post = (body: object, signal: AbortSignal, invite?: string): RequestInit => ({
    method: "POST",
    headers: {
      "Content-Type": "application/json", Authorization: `Bearer ${token}`,
      ...(invite ? { "X-Voice-Invite": invite } : {}),
    },
    body: JSON.stringify(body),
    signal: AbortSignal.any([signal, AbortSignal.timeout(27_000)]),
  });
  return {
    next: (signal: AbortSignal) => requestApi(`${base}/next`, isNext, post({}, signal)),
    answer: (id: string, body: ConfirmedAnswer, invite: string, signal: AbortSignal) =>
      requestApi(`${base}/assignments/${id}/answer`, isReceipt, post(body, signal, invite)),
    skip: (id: string, signal: AbortSignal) =>
      requestApi(`${base}/assignments/${id}/skip`, isReceipt, post({}, signal)),
  };
}
