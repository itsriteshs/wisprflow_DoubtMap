"use client";

import { useRef, useState } from "react";
import { SpeechOutput } from "@/features/voice/speech-output";
import { VoiceInput } from "@/features/voice/voice-input";
import { interpretCommand, type DraftContext, type TeacherIntent } from "@/lib/api/intent";
import type { VoiceScope } from "@/lib/api/voice";
import { secondary, SessionError } from "./ui";

export function TeacherCommand({ scope, draft, disabled, onBusy, onIntent, onTranscript, draftToken, title }: {
  scope: VoiceScope;
  draft?: DraftContext;
  disabled: boolean;
  onBusy: (value: boolean) => void;
  onIntent: (intent: TeacherIntent | null) => void | Promise<void>;
  onTranscript?: (text: string, invite: string) => void;
  draftToken?: string;
  title: string;
}) {
  const [transcript, setTranscript] = useState("");
  const [message, setMessage] = useState("");
  const [method, setMethod] = useState<TeacherIntent["method"]>();
  const [error, setError] = useState<unknown>(null);
  const [working, setWorking] = useState(false);
  const running = useRef(false);
  const lastInvite = useRef("");
  const [usedInvite, setUsedInvite] = useState(false);

  async function apply(text: string, invite: string) {
    if (running.current || disabled) return;
    running.current = true;
    lastInvite.current = invite;
    setUsedInvite(Boolean(invite));
    setTranscript(text);
    setMessage("");
    setMethod(undefined);
    setError(null);
    setWorking(true);
    onBusy(true);
    try {
      await onIntent(null);
      const intent = await interpretCommand({
        transcript: text, code: scope.code, draft, language: scope.language,
      }, invite, scope.token ?? draftToken);
      await onIntent(intent);
      setMessage(intent.message);
      setMethod(intent.method);
    } catch (reason) {
      setError(reason);
    } finally {
      running.current = false;
      setWorking(false);
      onBusy(false);
    }
  }

  return (
    <>
      <VoiceInput scope={scope} disabled={disabled || working}
        onConfirmed={(value, invite) => {
          onTranscript?.(value.transcript, invite);
          void apply(value.transcript, invite);
        }} />
      {working && <p role="status">Interpreting the command…</p>}
      {transcript && (
        <div className="transcript-card space-y-2">
          <h3 className="font-semibold">{title}</h3>
          {message && <p>{transcript}</p>}
          {method && <p className="text-sm">{method === "LLM" ? "Interpreted with Groq" : "Interpreted with basic commands"}</p>}
          <SpeechOutput text={message || transcript} language={scope.language ?? "en"} />
          <SessionError error={error} retry={() => { void apply(transcript, lastInvite.current); }} />
          {!!error && usedInvite && (
            <button type="button" className={secondary} disabled={disabled || working}
              onClick={() => { void apply(transcript, ""); }}>Use basic commands</button>
          )}
        </div>
      )}
    </>
  );
}
