"use client";

import { useCallback, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { SpeechOutput } from "@/features/voice/speech-output";
import { VoiceInput } from "@/features/voice/voice-input";
import type { Transcript } from "@/lib/api/voice";
import { ApiError } from "@/lib/api/client";
import { languages, sessionCode, sessionsApi, type Language } from "@/lib/api/sessions";
import { makeToken, rememberToken, storedToken, useStoredToken } from "./browser-session";
import { card, Countdown, field, primary, SessionError, Workspace } from "./ui";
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
    <Workspace title="Join a session">
      <form onSubmit={continueWithCode} className={`${card} space-y-4`}>
        <p>Enter the code from your teacher or open their joining link.</p>
        <div className="space-y-1">
          <label className="font-semibold" htmlFor="session-code">Session code</label>
          <input id="session-code" value={code} onChange={(event) => setCode(event.target.value)}
            className={field} autoCapitalize="characters" autoComplete="off" spellCheck={false} maxLength={16} required />
        </div>
        <SessionError error={error} />
        <button type="submit" className={primary}>Continue</button>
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
  const joined = sample && state && token && !unknownCredential && !terminal;
  const checking = token && !sample && !error;

  return (
    <Workspace title="Student session">
      <p>Session code <strong className="font-mono">{code}</strong></p>
      {checking && <p role="status">Loading session…</p>}
      {token && !unknownCredential && (
        <SessionError error={error} retry={terminal ? undefined : refresh} />
      )}
      {joined && (
        <section className={`${card} space-y-3`}>
          {state.status === "LOBBY" && <p role="status">Waiting for your teacher to start the assessment.</p>}
          {state.status === "ACTIVE" && (
            <>
              <p role="status">Assessment in progress.</p>
              {sample.timing && <>
                <Countdown timing={sample.timing} />
                <StudentVoiceCheck
                  code={code} roundId={state.round_id} token={token}
                  language={sample.data.language}
                  deadline={sample.timing.measuredAt + sample.timing.deadline - sample.timing.serverNow}
                />
              </>}
              <p>Diagnostic questions are pending. You can close this tab if you choose to stop participating.</p>
            </>
          )}
          {state.status === "COMPLETE" && <p role="status">The assessment has ended.</p>}
          <p className="text-sm text-slate-600">Language preference {languages[sample.data.language]}</p>
        </section>
      )}
      {(!token || unknownCredential) && !joined && (
        <form onSubmit={join} className={`${card} space-y-4`}>
          <p>Participation is voluntary. Classroom understanding checks use student responses. No personal names are needed, and you can skip participation. The practice voice check is optional. If you record, your audio is sent to Groq for transcription.</p>
          <div className="space-y-1">
            <label className="font-semibold" htmlFor="language">Language preference</label>
            <select id="language" className={field} value={language} onChange={(event) => setLanguage(event.target.value as Language)}>
              {Object.entries(languages).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
          </div>
          <label className="flex gap-2">
            <input type="checkbox" required checked={consent} onChange={(event) => setConsent(event.target.checked)} />
            I agree to join this classroom understanding check.
          </label>
          <SessionError error={joinError} />
          <div className="flex flex-wrap items-center gap-3">
            <button type="submit" className={primary} disabled={busy}>{busy ? "Joining…" : "Join assessment"}</button>
            <Link href="/" className="text-sm underline">Skip participation</Link>
          </div>
        </form>
      )}
      <Link href="/join" className="inline-block text-sm underline">Use a different code</Link>
    </Workspace>
  );
}


const voicePrompts: Record<Language, string> = {
  en: "Explain what happens to the congestion window during slow start.",
  hi: "समझाइए कि स्लो स्टार्ट के दौरान कंजेशन विंडो में क्या बदलाव होता है।",
  ta: "ஸ்லோ ஸ்டார்ட் நடைபெறும்போது கன்ஜெஷன் விண்டோ எப்படி மாறுகிறது என்பதை விளக்குங்கள்.",
  hinglish: "Slow start ke dauraan congestion window mein kya badlav hota hai? Samjhaiye.",
  tanglish: "Slow start nadakkumbodhu congestion window eppadi maarum nu sollunga.",
};

function StudentVoiceCheck({ code, roundId, token, language, deadline }: {
  code: string; roundId: string; token: string; language: Language; deadline: number;
}) {
  const [confirmed, setConfirmed] = useState<Transcript | null>(null);
  return (
    <section aria-labelledby="student-voice" className="space-y-3 rounded-lg border border-slate-200 p-4">
      <h2 id="student-voice" className="font-semibold">Practice voice check</h2>
      <p className="text-sm">This example is for checking input and playback. It creates no assessment result.</p>
      <SpeechOutput text={voicePrompts[language]} language={language} />
      <VoiceInput scope={{ purpose: "STUDENT_VOICE_CHECK", code, round_id: roundId, token, language }}
        deadline={deadline} onConfirmed={setConfirmed} />
      {confirmed && <div className="rounded-md bg-emerald-50 p-3">
        <h3 className="font-semibold">Confirmed practice response</h3>
        <p className="whitespace-pre-wrap">{confirmed.transcript}</p>
      </div>}
    </section>
  );
}
