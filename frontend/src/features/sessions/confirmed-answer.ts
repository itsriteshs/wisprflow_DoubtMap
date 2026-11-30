import type { ConfirmedAnswer } from "@/lib/api/conversation";
import type { Transcript } from "@/lib/api/voice";

export function confirmedAnswer(value: Transcript, turnIndex: number, attemptId: string): ConfirmedAnswer | null {
  if (value.transcript_status === "UNCERTAIN" || !value.transcript.trim()) return null;
  return {
    attempt_id: attemptId, turn_index: turnIndex, transcript: value.transcript.trim(),
    input_mode: value.input_mode, transcript_status: value.transcript_status,
  };
}
