import { isRecord, requestApi } from "./client";
import type { Language } from "./sessions";

export type VoiceScope = {
  purpose: "TEACHER_DRAFT" | "STUDENT_VOICE_CHECK" | "STUDENT_ANSWER" | "STUDENT_REFLECTION";
  language?: Language;
  code?: string;
  round_id?: string;
  assignment_id?: string;
  token?: string;
};

const flags = ["POSSIBLE_SILENCE", "LOW_SEGMENT_CONFIDENCE", "REPETITION"] as const;
export type UncertaintyFlag = typeof flags[number];

export type VoiceResponse = {
  transcript: string;
  detected_language?: string;
  uncertainty_flags: UncertaintyFlag[];
  requires_confirmation: true;
};

export type Transcript = {
  transcript: string;
  input_mode: "VOICE" | "TEXT";
  transcript_status: "CONFIRMED" | "EDITED" | "UNCERTAIN";
  detected_language?: string;
  uncertainty_flags: UncertaintyFlag[];
};

function isVoiceResponse(value: unknown): value is VoiceResponse {
  return isRecord(value) && typeof value.transcript === "string" && value.transcript.length > 0
    && value.requires_confirmation === true
    && (value.detected_language === undefined || typeof value.detected_language === "string")
    && Array.isArray(value.uncertainty_flags)
    && value.uncertainty_flags.every((item: unknown) => flags.some((flag) => flag === item));
}

export function transcribeAudio(
  audio: Blob, extension: string, scope: VoiceScope, invite: string, signal: AbortSignal,
): Promise<VoiceResponse> {
  const form = new FormData();
  const { token, ...metadata } = scope;
  form.set("audio", audio, `clip.${extension}`);
  for (const [name, value] of Object.entries(metadata)) {
    if (value) form.set(name, value);
  }
  const headers = new Headers({ "X-Voice-Invite": invite });
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return requestApi("voice/transcribe", isVoiceResponse, {
    method: "POST", headers, body: form,
    signal: AbortSignal.any([signal, AbortSignal.timeout(29_000)]),
  });
}
