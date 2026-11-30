"use client";

import { useEffect, useState } from "react";
import { api, type Capabilities } from "@/lib/api/client";
import type { Transcript, VoiceResponse, VoiceScope } from "@/lib/api/voice";
import { field, primary, secondary } from "@/features/sessions/ui";
import { useRecorder } from "./use-recorder";

type Props = {
  scope: VoiceScope;
  deadline?: number;
  initialInvite?: string;
  disabled?: boolean;
  onConfirmed: (transcript: Transcript, invite: string) => void;
  onCancel?: () => void;
  onError?: (message: string) => void;
};

function useCapabilities() {
  const [caps, setCaps] = useState<Capabilities | null>();
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const request = new AbortController();
    api.capabilities(AbortSignal.any([request.signal, AbortSignal.timeout(10_000)])).then((value) => {
      if (!request.signal.aborted) setCaps(value);
    }).catch(() => {
      if (!request.signal.aborted) setCaps(null);
    });
    return () => request.abort();
  }, [attempt]);
  return { caps, retry: () => { setCaps(undefined); setAttempt((value) => value + 1); } };
}

function Review({ result, onConfirm, disabled, maxLength }: {
  result: VoiceResponse; onConfirm: (text: string) => void; disabled: boolean; maxLength: number;
}) {
  const [draft, setDraft] = useState(result.transcript);
  const changed = draft.trim() !== result.transcript;
  const uncertain = result.uncertainty_flags.length > 0;
  return (
    <div className="space-y-2">
      <label className="block font-semibold">
        Review and edit transcript
        <textarea className={`${field} mt-1`} rows={4} value={draft} maxLength={maxLength}
          onChange={(event) => setDraft(event.target.value)} />
      </label>
      {draft.trim().length > maxLength && <p role="status">Shorten the transcript before confirming.</p>}
      {result.detected_language && <p className="text-sm">Detected language {result.detected_language}</p>}
      {uncertain && <p role="status">Parts of the recording may be unclear. Edit the transcript to clarify it, record again, or use text.</p>}
      <button type="button" className={primary}
        disabled={disabled || draft.trim().length > maxLength || !draft.trim() || (uncertain && !changed)}
        onClick={() => onConfirm(draft.trim())}>Confirm transcript</button>
    </div>
  );
}

export function VoiceInput({ scope, deadline, initialInvite = "", disabled = false, onConfirmed, onCancel, onError }: Props) {
  const { caps, retry } = useCapabilities();
  const [invite, setInvite] = useState(initialInvite);
  const [textMode, setTextMode] = useState(false);
  const [typed, setTyped] = useState("");
  const [cooldownUntil, setCooldownUntil] = useState(0);
  const [tickTime, setTickTime] = useState<number | null>(null);
  const maxLength = scope.purpose === "STUDENT_ANSWER" ? 4000 : 8000;
  const publicVoice = caps?.voice_access === "PUBLIC";
  const voiceAllowed = caps?.stt === "AVAILABLE" && (publicVoice || caps.voice_access === "INVITE_REQUIRED");
  const voiceRequest = publicVoice ? "public" : invite.trim();
  const expired = deadline !== undefined && tickTime !== null && tickTime >= deadline;
  const unavailable = disabled || expired;
  const recorder = useRecorder({
    scope, invite: voiceRequest, deadline, onCancel, onError,
    disabled: unavailable || !voiceAllowed,
  });
  const { state } = recorder;
  const active = ["REQUESTING_PERMISSION", "RECORDING", "PROCESSING"].includes(state.phase);
  const isCooldown = cooldownUntil > (tickTime ?? 0);

  useEffect(() => {
    if (state.phase !== "ERROR" || !state.retryAfter) return;
    const timer = setTimeout(() => setCooldownUntil(performance.now() + state.retryAfter! * 1_000), 0);
    return () => clearTimeout(timer);
  }, [state]);

  useEffect(() => {
    if (deadline === undefined && cooldownUntil === 0) return;
    const update = () => {
      const now = performance.now();
      setTickTime(now);
      if (cooldownUntil && now >= cooldownUntil) setCooldownUntil(0);
    };
    const initial = setTimeout(update, 0);
    const tick = setInterval(update, 250);
    return () => { clearTimeout(initial); clearInterval(tick); };
  }, [deadline, cooldownUntil]);

  function confirm(value: Transcript) {
    if (disabled || recorder.remaining() <= 0) return;
    onConfirmed(value, voiceRequest);
    setTextMode(false);
    setTyped("");
    recorder.markConfirmed();
  }

  function useText() {
    recorder.cancel();
    setTextMode(true);
  }

  return (
    <div className="voice-panel space-y-3" data-phase={state.phase}>
      <p className="voice-note">
        Recording is optional. Groq processes the clip under its service terms. DoubtMap discards it after transcription.
      </p>
      {caps === undefined && <p role="status">Checking microphone transcription availability…</p>}
      {caps === null && <div className="space-y-1">
        <p role="status">Could not check microphone transcription. You can still use text.</p>
        <button className={secondary} type="button" onClick={retry}>Retry voice availability</button>
      </div>}
      {caps && !voiceAllowed && <p role="status">
        {caps.voice_access === "GUARD_NOT_CONFIGURED" ? "Voice access is not configured on this server. Use text instead."
          : caps.stt === "KEY_NOT_SET" ? "The speech provider key is missing. Use text instead."
          : "Microphone transcription is unavailable in this mode. Use text instead."}
      </p>}
      {voiceAllowed && !publicVoice && !unavailable && !textMode && (
        <label className="block text-sm font-semibold">
          Voice access code
          <input className={`${field} mt-1`} type="password" autoComplete="off" value={invite}
            disabled={active} onChange={(event) => setInvite(event.target.value)} maxLength={256} />
        </label>
      )}
      {state.phase === "REQUESTING_PERMISSION" && <p role="status">Waiting for microphone permission…</p>}
      {state.phase === "RECORDING" && <p role="status" className="font-semibold">
        <span className="record-dot" aria-hidden="true" />Recording · {state.elapsed} / 20 seconds
      </p>}
      {state.phase === "PROCESSING" && <p role="status">Processing the recording…</p>}
      {state.phase === "ERROR" && <p role="alert">
        {state.message}{isCooldown && ` Retry in ${Math.ceil((cooldownUntil - (tickTime ?? 0)) / 1_000)} seconds.`}
      </p>}
      {state.phase === "CONFIRMED" && <p role="status">Transcript confirmed.</p>}
      {unavailable && <p role="status">Input is closed.</p>}
      {state.phase === "REVIEW" && !textMode && (
        <Review result={state.result} maxLength={maxLength} disabled={unavailable} onConfirm={(transcript) => confirm({
          transcript, input_mode: "VOICE",
          transcript_status: transcript === state.result.transcript ? "CONFIRMED" : "EDITED",
          detected_language: state.result.detected_language,
          uncertainty_flags: state.result.uncertainty_flags,
        })} />
      )}
      {textMode && (
        <div className="space-y-2">
          <label className="block font-semibold">
            Transcript text
            <textarea className={`${field} mt-1`} rows={4} value={typed} maxLength={maxLength}
              onChange={(event) => setTyped(event.target.value)} />
          </label>
          <button className={primary} type="button" disabled={unavailable || !typed.trim()} onClick={() => confirm({
            transcript: typed.trim(), input_mode: "TEXT", transcript_status: "CONFIRMED", uncertainty_flags: [],
          })}>Confirm text</button>
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        {voiceAllowed && !active && !textMode && recorder.canRecordAgain && (
          <button className={`${primary} voice-record`} type="button" disabled={!voiceRequest || isCooldown || unavailable}
            onClick={() => { void recorder.start(); }}>
            <span className="mic-icon" aria-hidden="true" />
            {state.phase === "REVIEW" || state.phase === "ERROR" ? "Record again" : "Start microphone"}
          </button>
        )}
        {!recorder.canRecordAgain && !active && !textMode && state.phase !== "CONFIRMED" &&
          <p role="status">Recording retries used. You can confirm the review or use text.</p>}
        {state.phase === "RECORDING" && <button className={primary} type="button" onClick={recorder.stop}>Stop recording</button>}
        {!textMode && <button className={secondary} type="button" disabled={unavailable} onClick={useText}>Use text instead</button>}
        {(active || state.phase === "REVIEW" || textMode) && (
          <button className={secondary} type="button" onClick={() => {
            recorder.cancel();
            setTextMode(false);
            setTyped("");
          }}>Cancel</button>
        )}
      </div>
    </div>
  );
}
