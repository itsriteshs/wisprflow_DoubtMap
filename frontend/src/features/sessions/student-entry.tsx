"use client";

import { MicrophoneTest } from "@/features/voice/voice-input";

import { useCallback, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { StudentConversation } from "./student-conversation";
import { StudentRecap } from "./student-recap";
import { classroomConversation } from "@/lib/api/conversation";
import { ApiError } from "@/lib/api/client";
import { languages, sessionCode, sessionsApi, type Language } from "@/lib/api/sessions";
import { makeToken, rememberToken, storedToken, temporarySession, useStoredToken } from "./browser-session";
import { card, Countdown, field, primary, secondary, SessionError, Workspace } from "./ui";
import { useSessionPoll } from "./use-session-poll";

export function JoinByCode() {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [error, setError] = useState<unknown>(null);
  function continueWithCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = code.trim().toUpperCase();
    if (!sessionCode.test(normalized)) {
      setError(new Error("Enter the eight-character session code from your teacher."));
      return;
    }
    router.push(`/student/${normalized}`);
  }

  return (
    <Workspace title="Join your class" variant="join">
      <form onSubmit={continueWithCode} className={`${card} space-y-4`}>
        <p>Enter the code from your teacher or open their joining link.</p>
        <div className="space-y-1">
          <label className="font-semibold" htmlFor="session-code">Session code</label>
          <input id="session-code" value={code} onChange={(event) => setCode(event.target.value)}
            className={field} autoCapitalize="characters" autoComplete="off" spellCheck={false} maxLength={16} required />
        </div>
        <SessionError error={error} />
        <button type="submit" className="button-blue w-full">Continue</button>
        <MicrophoneTest />
      </form>
    </Workspace>
  );
}

export function StudentEntry({ code }: { code: string }) {
  const stored = useStoredToken("student", code);
  const [tokenOverride, setToken] = useState<string | null>();
  const token = tokenOverride === undefined ? stored : tokenOverride;
  const [language, setLanguage] = useState<Language>("en");
  const [consent, setConsent] = useState(false);
  const [dismissedRound, setDismissedRound] = useState<string | null>(null);
  const [priorSelection, setPriorSelection] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [joinError, setJoinError] = useState<unknown>(null);
  const request = useCallback((signal: AbortSignal) => sessionsApi.student(code, token!, signal), [code, token]);
  const valid = sessionCode.test(code);
  const { sample, error, refresh } = useSessionPoll(token && valid ? request : null);

  async function join(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!consent) {
      setJoinError(new Error("Confirm that you agree to join."));
      return;
    }
    setJoinError(null);
    setToken(null);
    setBusy(true);
    try {
      const candidate = storedToken("student", code) ?? makeToken("student");
      rememberToken("student", code, candidate);
      await sessionsApi.join(code, candidate, language);
      setToken(candidate);
      if (candidate === token) refresh();
    } catch (reason) {
      setJoinError(reason);
    } finally {
      setBusy(false);
    }
  }

  if (!valid) {
    return (
      <Workspace title="Invalid session code">
        <p>Enter the eight-character code from your teacher.</p>
        <Link href="/join" className="underline">Enter a session code</Link>
      </Workspace>
    );
  }
  const unknownCredential = error instanceof ApiError && error.status === 401;
  const terminal = error instanceof ApiError && [403, 404, 410, 422].includes(error.status);
  const state = sample?.data.round_state;
  const priorRound = sample?.data.previous_round_id ?? null;
  const viewingPrior = Boolean(priorRound && state?.status !== "ACTIVE" && priorSelection === state?.round_id);
  const recapRound = viewingPrior ? priorRound : state?.status === "COMPLETE" && sample?.data.is_round_member ? state.round_id : null;
  const joined = sample && state && token && !unknownCredential && !terminal;
  const checking = token && !sample && !error;

  async function optIn() {
    if (!state || !token || busy) return;
    setBusy(true);
    setJoinError(null);
    try {
      await classroomConversation(code, state.round_id, token).next(AbortSignal.timeout(10_000));
      refresh();
    } catch (reason) {
      setJoinError(reason);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Workspace title={joined ? "Understanding check" : "Join your class"} variant={joined ? "student" : "join"}>
      <p>Session code <strong className="font-mono">{code}</strong></p>
      {checking && <p role="status">Loading session…</p>}
      {token && !unknownCredential && (
        <SessionError error={error} retry={terminal ? undefined : refresh} />
      )}
      {joined && (
        <section className={`${card} space-y-3`}>
          {temporarySession("student", code) && <p role="status">Browser storage is unavailable. Keep this tab open to keep your place.</p>}
          <h2 className="font-semibold">{sample.data.topic_title}</h2>
          {state.kind === "REASSESS" && !sample.data.is_round_member && state.status !== "COMPLETE" && (
            dismissedRound === state.round_id ? <p role="status">You skipped the optional follow-up check.</p> : (
              <div className="space-y-2">
                <p>Your teacher is offering an optional follow-up check with new questions.</p>
                <button type="button" className={primary} disabled={busy} onClick={() => void optIn()}>Join follow-up check</button>
                <button type="button" className={secondary} disabled={busy} onClick={() => setDismissedRound(state.round_id)}>Skip follow-up check</button>
                <SessionError error={joinError} />
              </div>
            )
          )}
          {sample.data.is_round_member && state.status === "LOBBY" && <p role="status">Waiting for your teacher to start the assessment.</p>}
          {state.status === "ACTIVE" && <>
            <p role="status">Assessment in progress.</p>
            {sample.timing && <Countdown timing={sample.timing} />}
          </>}
          {state.status === "COMPLETE" && <p role="status">The assessment has ended.</p>}
          {priorRound && state.status !== "ACTIVE" && <button type="button" className={secondary} aria-expanded={viewingPrior}
            onClick={() => setPriorSelection(viewingPrior ? null : state.round_id)}>
            {viewingPrior ? "Close earlier recap" : "View earlier learning recap"}
          </button>}
          {recapRound && <StudentRecap key={`recap:${recapRound}`} code={code} roundId={recapRound}
            token={token} language={sample.data.language} />}
          {sample.data.is_round_member && state.status !== "LOBBY" && sample.timing && (
            <StudentConversation key={`conversation:${state.round_id}`}
              code={code} roundId={state.round_id} token={token}
              deadline={sample.timing.measuredAt + sample.timing.deadline - sample.timing.serverNow}
              closed={state.status === "COMPLETE"} language={sample.data.language}
            />
          )}
          <p className="text-sm text-slate-600">Language preference {languages[sample.data.language]}</p>
        </section>
      )}
      {(!token || unknownCredential) && !joined && (
        <form onSubmit={join} className={`${card} space-y-4`}>
          <p>Participation is voluntary. You can join without a name or account. If you choose to record, Groq transcribes the clip. Confirmed responses may be checked by Groq and stored as classroom evidence.</p>
          <div className="space-y-1">
            <label className="font-semibold" htmlFor="language">Language preference</label>
            <select id="language" className={field} value={language} onChange={(event) => setLanguage(event.target.value as Language)}>
              {Object.entries(languages).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
          </div>
          <label className="choice-row flex items-start gap-2">
            <input type="checkbox" required checked={consent} onChange={(event) => setConsent(event.target.checked)} />
            I agree to join this classroom understanding check.
          </label>
          <SessionError error={joinError} />
          <div className="flex flex-wrap items-center gap-3">
            <button type="submit" className="button-blue w-full" disabled={busy}>{busy ? "Joining…" : "Join assessment"}</button>
            <MicrophoneTest />
            <Link href="/" className="text-sm underline">Skip participation</Link>
          </div>
        </form>
      )}
      <Link href="/join" className="inline-block text-sm underline">Use a different code</Link>
    </Workspace>
  );
}
