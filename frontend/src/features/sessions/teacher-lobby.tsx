"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import QRCode from "qrcode";
import { SpeechOutput } from "@/features/voice/speech-output";
import { dashboardApi, type InterventionPlan } from "@/lib/api/dashboard";
import type { ApprovedGraph } from "@/lib/api/sessions";
import { ClassroomDashboard } from "./classroom-dashboard";
import { ApiError } from "@/lib/api/client";
import { sessionCode, sessionsApi } from "@/lib/api/sessions";
import { joiningUrl, removeTeacherToken, useStoredToken } from "./browser-session";
import { card, Countdown, field, primary, secondary, SessionError, Workspace } from "./ui";
import { TeacherCommand } from "./teacher-command";
import { useSessionPoll } from "./use-session-poll";

function Invitation({ code }: { code: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [link, setLink] = useState<string | null>(null);
  const [qrError, setQrError] = useState<unknown>(null);
  const [copyMessage, setCopyMessage] = useState("");
  const [qrAttempt, setQrAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    const target = canvas.current;
    async function display() {
      try {
        const url = joiningUrl(window.location.origin, code);
        setLink(url);
        if (target) await QRCode.toCanvas(target, url, { width: 220, margin: 4, errorCorrectionLevel: "M" });
        if (!cancelled) setQrError(null);
      } catch {
        if (!cancelled) setQrError(new Error("Could not generate the QR code or joining link. Share the session code or try again."));
      }
    }
    void Promise.resolve().then(() => { if (!cancelled) void display(); });
    return () => { cancelled = true; };
  }, [code, qrAttempt]);

  async function copyLink() {
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link);
      setCopyMessage("Joining link copied.");
    } catch {
      setCopyMessage("Clipboard unavailable. Select and copy the joining URL above.");
    }
  }

  return (
    <section className={`${card} space-y-3`}>
      <h2 className="text-xl font-semibold">Invite students</h2>
      <p>Session code <strong data-testid="session-code" className="ml-2 font-mono text-xl tracking-wider">{code}</strong></p>
      <canvas ref={canvas} role="img" hidden={!!qrError || !link} aria-label="Student joining QR code" />
      {link && (
        <>
          <p className="break-all">
            <a href={link} aria-label="Student joining URL" className="text-emerald-800 underline">{link}</a>
          </p>
          <button className={secondary} type="button" onClick={copyLink}>Copy link</button>
        </>
      )}
      <p role="status">{copyMessage}</p>
      <SessionError error={qrError} retry={() => setQrAttempt((attempt) => attempt + 1)} />
    </section>
  );
}

export function TeacherLobby({ code }: { code: string }) {
  const token = useStoredToken("teacher", code);
  const cached = useRef<{ code: string; token: string; round: string; graph: ApprovedGraph } | null>(null);
  const request = useCallback(async (signal: AbortSignal) => {
    let current = cached.current;
    if (!current || current.code !== code || current.token !== token) {
      const server = await sessionsApi.teacher(code, token!, signal);
      current = { code, token: token!, round: server.round_state.round_id, graph: server.approved_graph };
      if (!signal.aborted) cached.current = current;
    }
    const dashboard = await dashboardApi.get(code, current.round, token!, signal);
    return { round_state: dashboard.state, approved_graph: current.graph, dashboard };
  }, [code, token]);
  const { sample, error, refresh } = useSessionPoll(token && sessionCode.test(code) ? request : null, true);
  const [actionError, setActionError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const acting = useRef(false);
  const [interpreting, setInterpreting] = useState(false);
  const [startProposal, setStartProposal] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleted, setDeleted] = useState(false);
  const [focus, setFocus] = useState("");
  const [minutes, setMinutes] = useState(5);
  const [plan, setPlan] = useState<InterventionPlan | null>(null);
  const [planError, setPlanError] = useState<unknown>(null);
  const [planBusy, setPlanBusy] = useState(false);
  const planning = useRef(false);

  if (!sessionCode.test(code)) {
    return <Workspace title="Invalid session code"><p>Use the eight-character code or link from the teacher workspace.</p></Workspace>;
  }
  if (deleted) {
    return <Workspace title="Session deleted"><Link href="/teacher/new" className="underline">Create another assessment</Link></Workspace>;
  }
  if (!token) {
    return (
      <Workspace title="Teacher access required">
        <p>Open the original teacher tab to manage this session. The joining code only lets students join.</p>
        <Link href="/teacher/new" className="underline">Create an assessment</Link>
      </Workspace>
    );
  }

  const state = sample?.data.round_state;
  const terminal = error instanceof ApiError && [401, 403, 404, 410].includes(error.status);

  async function act(action: "start" | "end" | "delete") {
    if (!state || !token || acting.current || interpreting) return;
    acting.current = true;
    setBusy(true);
    setActionError(null);
    try {
      if (action === "delete") {
        await sessionsApi.delete(code, token);
        setDeleted(true);
        removeTeacherToken(code);
      } else {
        await sessionsApi.changeRound(code, state.round_id, token, action);
        if (action === "start") setStartProposal(false);
        refresh();
      }
    } catch (reason) {
      setActionError(reason);
      refresh();
    } finally {
      acting.current = false;
      setBusy(false);
    }
  }

  async function requestPlan(budget: number, concept?: string) {
    if (!state || !token || planning.current) return;
    planning.current = true;
    setPlanBusy(true);
    setPlanError(null);
    try {
      setPlan(await dashboardApi.plan(code, state.round_id, token, budget, concept));
      if (concept) setFocus(concept);
      refresh();
    } catch (reason) {
      setPlanError(reason);
    } finally {
      planning.current = false;
      setPlanBusy(false);
    }
  }

  return (
    <Workspace title="Teacher session">
      {!!error && !terminal && sample && <p role="status">Connection interrupted. Showing the last received session state.</p>}
      <SessionError error={error} retry={terminal ? undefined : refresh} />
      {!state && !error && <p role="status">Loading classroom session…</p>}
      {terminal && <Link href="/teacher/new" className="underline">Create an assessment</Link>}
      {sample && state && !terminal && (
        <>
          <section className={`${card} space-y-4`}>
            <h2 className="text-xl font-semibold">{sample.data.approved_graph.title}</h2>
            <p role="status" className="font-semibold">
              {state.status === "LOBBY" ? "Lobby open" : state.status === "ACTIVE" ? "Assessment in progress" : "Assessment complete"}
            </p>
            <p data-testid="participant-count">Participants joined <strong>{state.joined_count}</strong></p>
            {state.expected_size !== null && <p>Expected classroom size {state.expected_size}</p>}
            <p>Assessment duration {state.duration_seconds} seconds</p>
            {state.status === "ACTIVE" && sample.timing && <Countdown timing={sample.timing} />}
            <SessionError error={actionError} />
            <div className="flex flex-wrap gap-2">
              {state.status === "LOBBY" && (
                <button type="button" className={primary} disabled={busy || interpreting} onClick={() => act("start")}>Start assessment</button>
              )}
              {state.status === "ACTIVE" && (
                <button type="button" className={primary} disabled={busy || interpreting} onClick={() => act("end")}>End assessment</button>
              )}
              <button type="button" className={secondary} disabled={busy || interpreting} onClick={() => setConfirmDelete(true)}>Delete session</button>
            </div>
            {confirmDelete && (
              <div className="space-y-2 rounded-md bg-amber-50 p-3">
                <p>Delete this session and its participant records?</p>
                <div className="flex flex-wrap gap-2">
                  <button type="button" disabled={busy || interpreting} className={secondary} onClick={() => setConfirmDelete(false)}>Cancel</button>
                  <button type="button" disabled={busy || interpreting} className={primary} onClick={() => act("delete")}>Confirm deletion</button>
                </div>
              </div>
            )}
          </section>
          {state.status !== "COMPLETE" && <Invitation code={code} />}
          <ClassroomDashboard graph={sample.data.approved_graph} data={sample.data.dashboard}
            focus={focus} onFocus={setFocus} />
          <section className={`${card} space-y-3`}>
              <h2 className="text-xl font-semibold">Teaching support</h2>
              <TeacherCommand scope={{ purpose: "TEACHER_DRAFT", language: "en", code, token, round_id: state.round_id }}
                disabled={busy} onBusy={setInterpreting}
                onIntent={async (intent) => {
                  setStartProposal(intent?.action === "START_ROUND");
                  if (intent?.action === "REQUEST_INTERVENTION" && intent.minutes) {
                    setMinutes(intent.minutes);
                    await requestPlan(intent.minutes, intent.concept_ids[0]);
                  }
                }}
                title="Confirmed assessment instruction" />
              {startProposal && state.status === "LOBBY" && (
                <div className="flex gap-2">
                  <button type="button" className={primary} disabled={busy || interpreting}
                    onClick={() => act("start")}>Confirm and start timer</button>
                  <button type="button" className={secondary} disabled={busy || interpreting}
                    onClick={() => setStartProposal(false)}>Dismiss</button>
                </div>
              )}
              <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => {
                event.preventDefault();
                void requestPlan(minutes);
              }}>
                <label className="text-sm font-semibold">Teaching time (minutes)
                  <input type="number" className={field} min={1} max={15} step={1} required
                    value={minutes || ""} onChange={(event) => setMinutes(Number(event.target.value))} />
                </label>
                <button type="submit" className={secondary} disabled={planBusy}>Get teaching plan</button>
              </form>
              <SessionError error={planError} retry={() => { void requestPlan(minutes); }} />
              {planBusy && <p role="status">Preparing the teaching plan…</p>}
              {plan && (
                <div className="space-y-3" aria-label="Teaching plan">
                  <h3 className="font-semibold">{plan.minutes}-minute teaching plan</h3>
                  <SpeechOutput language="en" text={plan.steps.length
                    ? `${plan.steps[0].affected_count} assessed participants support the first recommended review. ${plan.steps[0].explanation}`
                    : plan.message} />
                  <p>{plan.planned_minutes} minutes planned of {plan.minutes} available</p>
                  <ol className="space-y-3">{plan.steps.map((item) => (
                    <li key={item.intervention_id}>
                      <h4 className="font-semibold">{item.estimated_minutes} min · {item.explanation}</h4>
                      <p>{item.affected_count} participants with this finding · {item.downstream_count} downstream concepts
                        {item.affected_count < 3 ? " · Limited evidence" : ""}</p>
                      {item.analogy && <p>{item.analogy}</p>}
                      <ul className="list-disc pl-5">{item.steps.map((step) => <li key={step}>{step}</li>)}</ul>
                      {item.demonstration && !item.steps.includes(item.demonstration) && <p>Demonstration · {item.demonstration}</p>}
                    </li>
                  ))}</ol>
                  {!!plan.reassessment_minutes && <p>Reserve {plan.reassessment_minutes} minute for a brief follow-up check.</p>}
                </div>
              )}
            </section>
        </>
      )}
    </Workspace>
  );
}
