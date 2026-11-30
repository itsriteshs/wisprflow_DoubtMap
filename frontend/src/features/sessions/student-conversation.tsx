"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { SpeechOutput } from "@/features/voice/speech-output";
import { VoiceInput } from "@/features/voice/voice-input";
import { api as foundation, ApiError, type Capabilities } from "@/lib/api/client";
import { classroomConversation, type Assignment, type ConfirmedAnswer } from "@/lib/api/conversation";
import type { Transcript } from "@/lib/api/voice";
import type { Language } from "@/lib/api/sessions";
import { confirmedAnswer } from "./confirmed-answer";
import { secondary, SessionError } from "./ui";

export function StudentConversation({ code, roundId, token, deadline, closed, language }: {
  code: string; roundId: string; token: string; deadline: number; closed: boolean; language: Language;
}) {
  const api = useMemo(() => classroomConversation(code, roundId, token), [code, roundId, token]);
  const [assignment, setAssignment] = useState<Assignment | null>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState<ConfirmedAnswer | null>(null);
  const [invite, setInvite] = useState("");
  const [basic, setBasic] = useState(false);
  const [capabilities, setCapabilities] = useState<Capabilities>();
  const [allowGemini, setAllowGemini] = useState(false);
  const [receipt, setReceipt] = useState("");
  const [reflection, setReflection] = useState(false);
  const [reflectionPending, setReflectionPending] = useState<{ submission_id: string; transcript: string } | null>(null);
  const [accepted, setAccepted] = useState(false);
  const [reload, setReload] = useState(0);
  const lifetime = useRef<AbortController | null>(null);
  const submitting = useRef(false);

  useEffect(() => {
    const request = new AbortController();
    void foundation.capabilities(request.signal).then((value) => {
      if (!request.signal.aborted) setCapabilities(value);
    }).catch(() => {});
    return () => request.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    lifetime.current = controller;
    let timer: ReturnType<typeof setTimeout>;
    function load() {
      void api.next(controller.signal).then((result) => {
        if (controller.signal.aborted) return;
        setError(null);
        setAssignment(result.assignment);
        setReflection(result.state === "REFLECTION");
        if (result.state === "PROCESSING") timer = setTimeout(load, 900);
      }).catch((reason) => {
        if (!controller.signal.aborted) setError(reason);
      });
    }
    load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [api, reload]);

  async function send(answer: ConfirmedAnswer, codeValue: string, forceBasic = false) {
    const request = lifetime.current;
    if (!assignment || !request || submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setError(null);
    setPending(answer);
    setBasic(forceBasic || capabilities?.mode === "KEYLESS" || (!codeValue && capabilities?.voice_access === "INVITE_REQUIRED"));
    try {
      const check = () => api.receipt(assignment.assignment_id, answer.attempt_id, request.signal);
      let result;
      if (accepted || performance.now() >= deadline) {
        result = await check();
      } else {
        try {
          result = await api.answer(assignment.assignment_id, { ...answer, allow_gemini: allowGemini, basic_checking: forceBasic },
            codeValue, request.signal);
        } catch (reason) {
          if (reason instanceof ApiError && reason.status < 500) throw reason;
          // A reply can be lost after the transaction committed. Try the receipt
          // first and preserve the same response ID if the request must be retried.
          result = await check().catch(() => { throw reason; });
        }
      }
      if (result.state === "PROCESSING") setAccepted(true);
      while (result.state === "PROCESSING" && !request.signal.aborted) {
        await new Promise((resolve) => setTimeout(resolve, 850));
        if (request.signal.aborted) return;
        result = await check();
      }
      if (request.signal.aborted || result.state === "PROCESSING") return;
      setPending(null);
      setAccepted(false);
      if (result.state === "FOLLOWUP" && result.assignment) {
        setAssignment(result.assignment);
        setReceipt("");
      } else {
        setReceipt(result.state === "FAILED" ? result.message : "");
        setAssignment(result.participant_complete ? null : undefined);
        if (!result.participant_complete) setReload((value) => value + 1);
      }
    } catch (reason) {
      if (!request.signal.aborted) setError(reason);
    } finally {
      submitting.current = false;
      if (!request.signal.aborted) setBusy(false);
    }
  }

  function confirm(transcript: Transcript, access: string) {
    if (!assignment || submitting.current) return;
    const answer = confirmedAnswer(transcript, assignment.turn_index, crypto.randomUUID());
    if (!answer) return;
    setInvite(access);
    void send(answer, access);
  }

  async function skip() {
    const request = lifetime.current;
    if (!assignment || !request || submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setError(null);
    try {
      const result = await api.skip(assignment.assignment_id, request.signal);
      if (request.signal.aborted) return;
      setReceipt("");
      setPending(null);
      setAssignment(result.participant_complete ? null : undefined);
      if (!result.participant_complete) setReload((value) => value + 1);
    } catch (reason) {
      if (!request.signal.aborted) setError(reason);
    } finally {
      submitting.current = false;
      if (!request.signal.aborted) setBusy(false);
    }
  }

  async function saveReflection(value: { submission_id: string; transcript: string } | null, access = invite) {
    const request = lifetime.current;
    if (!request || submitting.current || closed) return;
    submitting.current = true;
    setBusy(true);
    setError(null);
    setReflectionPending(value);
    try {
      const result = await api.reflection(value ? { ...value, allow_gemini: allowGemini } : null, request.signal, access);
      if (request.signal.aborted) return;
      setReflection(false);
      setReflectionPending(null);
      setReceipt(result.saved ? "Your reflection was saved." : "");
    } catch (reason) {
      if (!request.signal.aborted) setError(reason);
    } finally {
      submitting.current = false;
      if (!request.signal.aborted) setBusy(false);
    }
  }

  const geminiConsent = capabilities?.gemini_diagnostics && !closed && <label className="flex items-start gap-2 text-sm">
    <input type="checkbox" checked={allowGemini} disabled={busy || accepted}
      onChange={(event) => setAllowGemini(event.target.checked)} />
    Allow Gemini to check my confirmed text if needed. Do not include names or private details.
  </label>;

  if (reflection && !closed) return (
    <section className="space-y-3 rounded-lg border border-slate-200 p-4" aria-label="Optional reflection">
      <h2 className="font-semibold">Optional reflection</h2>
      <p>In your own words, what did you understand from today’s lesson, and what is still unclear?</p>
      {geminiConsent}
      <VoiceInput scope={{ purpose: "STUDENT_REFLECTION", code, round_id: roundId, token, language }}
        initialInvite={invite} deadline={deadline} disabled={busy || !!reflectionPending}
        onConfirmed={(value, access) => {
          setInvite(access);
          void saveReflection({ submission_id: crypto.randomUUID(), transcript: value.transcript }, access);
        }} />
      <button type="button" className={secondary} disabled={busy || !!reflectionPending}
        onClick={() => void saveReflection(null)}>Skip reflection</button>
      <SessionError error={error} retry={busy ? undefined : () => void saveReflection(reflectionPending)} />
    </section>
  );

  const checking = busy || assignment?.status === "PROCESSING";
  return (
    <section aria-labelledby="student-question" className="space-y-3 rounded-lg border border-slate-200 p-4">
      <h2 id="student-question" className="font-semibold">
        {assignment === null || (closed && !checking) ? "Understanding check complete" : assignment?.followup_count ? "Follow-up question" : "Assessment question"}
      </h2>
      {assignment === undefined && !error && <p role="status">Loading your question…</p>}
      {receipt && <p role="status">{receipt}</p>}
      {(assignment === null || (closed && !checking)) && !receipt && <p>Thank you for participating in the classroom understanding check.</p>}
      {assignment === null && !closed && <p>Waiting for the teacher to finish the round before sharing your recap.</p>}
      {checking && <p role="status">Response received. Checking it…</p>}
      {basic && <p className="text-sm">Basic checking uses limited, curated reasoning rules.</p>}
      <SessionError error={error} retry={busy ? undefined : () => {
        if (pending) void send(pending, basic ? "" : invite, basic);
        else setReload((value) => value + 1);
      }} />
      {!!error && pending && !basic && !accepted && (
        <button type="button" className={secondary} onClick={() => { void send(pending, "", true); }}>
          Retry with basic checking
        </button>
      )}
      {assignment && (!closed || checking) && (
        <>
          {assignment.question_language && assignment.question_language !== assignment.language && (
            <p className="voice-note">This question is available in English. You can answer in your preferred language.</p>
          )}
          <SpeechOutput text={assignment.question_text} language={assignment.question_language ?? assignment.language} />
          <p className="text-sm">Review your answer before you submit it.</p>
          {geminiConsent}
          <VoiceInput key={`${assignment.assignment_id}:${assignment.turn_index}`} initialInvite={invite}
            scope={{ purpose: "STUDENT_ANSWER", code, round_id: roundId, assignment_id: assignment.assignment_id,
              token, language: assignment.language }}
            disabled={closed || checking || !!pending} deadline={deadline} onConfirmed={(value, access) => {
              setReceipt("");
              confirm(value, access);
            }} />
          <button type="button" className={secondary} disabled={closed || checking} onClick={() => { void skip(); }}>
            Skip question
          </button>
        </>
      )}
    </section>
  );
}
