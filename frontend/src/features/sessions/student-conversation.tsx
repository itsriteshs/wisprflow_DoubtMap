"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { SpeechOutput } from "@/features/voice/speech-output";
import { VoiceInput } from "@/features/voice/voice-input";
import { classroomConversation, type Assignment, type ConfirmedAnswer } from "@/lib/api/conversation";
import type { Transcript } from "@/lib/api/voice";
import { confirmedAnswer } from "./confirmed-answer";
import { secondary, SessionError } from "./ui";

export function StudentConversation({ code, roundId, token, deadline }: {
  code: string; roundId: string; token: string; deadline: number;
}) {
  const api = useMemo(() => classroomConversation(code, roundId, token), [code, roundId, token]);
  const [assignment, setAssignment] = useState<Assignment | null>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState<ConfirmedAnswer | null>(null);
  const [invite, setInvite] = useState("");
  const [basic, setBasic] = useState(false);
  const [receipt, setReceipt] = useState("");
  const [reload, setReload] = useState(0);
  const lifetime = useRef<AbortController | null>(null);
  const submitting = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    lifetime.current = controller;
    let timer: ReturnType<typeof setTimeout>;
    function load() {
      void api.next(controller.signal).then((result) => {
        if (controller.signal.aborted) return;
        setError(null);
        setAssignment(result.assignment);
        if (result.state === "PROCESSING") timer = setTimeout(load, 900);
      }).catch((reason) => {
        if (!controller.signal.aborted) setError(reason);
      });
    }
    load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [api, reload]);

  async function send(answer: ConfirmedAnswer, codeValue: string) {
    const request = lifetime.current;
    if (!assignment || !request || submitting.current || performance.now() >= deadline) return;
    submitting.current = true;
    setBusy(true);
    setError(null);
    setPending(answer);
    setBasic(!codeValue);
    try {
      let result = await api.answer(assignment.assignment_id, answer, codeValue, request.signal);
      while (result.state === "PROCESSING" && !request.signal.aborted && performance.now() < deadline) {
        await new Promise((resolve) => setTimeout(resolve, 850));
        if (request.signal.aborted || performance.now() >= deadline) return;
        result = await api.answer(assignment.assignment_id, answer, codeValue, request.signal);
      }
      if (request.signal.aborted || result.state === "PROCESSING") return;
      setPending(null);
      if (result.state === "FOLLOWUP" && result.assignment) {
        setAssignment(result.assignment);
        setReceipt("");
      } else {
        setReceipt(result.message);
        setAssignment(undefined);
        setReload((value) => value + 1);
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
      setReceipt(result.message);
      setPending(null);
      setAssignment(undefined);
      setReload((value) => value + 1);
    } catch (reason) {
      if (!request.signal.aborted) setError(reason);
    } finally {
      submitting.current = false;
      if (!request.signal.aborted) setBusy(false);
    }
  }

  const checking = busy || assignment?.status === "PROCESSING";
  return (
    <section aria-labelledby="student-question" className="space-y-3 rounded-lg border border-slate-200 p-4">
      <h2 id="student-question" className="font-semibold">
        {assignment?.followup_count ? "Follow-up question" : assignment === null ? "Understanding check complete" : "Assessment question"}
      </h2>
      {assignment === undefined && !error && <p role="status">Loading your question…</p>}
      {receipt && <p role="status">{receipt}</p>}
      {assignment === null && !receipt && <p>Thank you for participating in the classroom understanding check.</p>}
      {checking && <p role="status">Checking your response…</p>}
      {basic && <p className="text-sm">Basic checking uses limited, curated reasoning rules.</p>}
      <SessionError error={error} retry={checking ? undefined : () => {
        if (pending) void send(pending, basic ? "" : invite);
        else setReload((value) => value + 1);
      }} />
      {!!error && pending && !basic && (
        <button type="button" className={secondary} onClick={() => { void send(pending, ""); }}>
          Retry with basic checking
        </button>
      )}
      {assignment && (
        <>
          {assignment.question_language && assignment.question_language !== assignment.language && (
            <p className="voice-note">This question is available in English. You can answer in your preferred language.</p>
          )}
          <SpeechOutput text={assignment.question_text} language={assignment.question_language ?? assignment.language} />
          <p className="text-sm">Review your answer before you submit it.</p>
          <VoiceInput key={`${assignment.assignment_id}:${assignment.turn_index}`} initialInvite={invite}
            scope={{ purpose: "STUDENT_ANSWER", code, round_id: roundId, assignment_id: assignment.assignment_id,
              token, language: assignment.language }}
            disabled={checking || !!pending} deadline={deadline} onConfirmed={confirm} />
          <button type="button" className={secondary} disabled={checking} onClick={() => { void skip(); }}>
            Skip question
          </button>
        </>
      )}
    </section>
  );
}
