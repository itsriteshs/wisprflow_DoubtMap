"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import QRCode from "qrcode";
import { SpeechOutput } from "@/features/voice/speech-output";
import { dashboardApi, type InterventionPlan } from "@/lib/api/dashboard";
import type { SimulationConfig } from "@/lib/api/sessions";
import type { TeacherIntent } from "@/lib/api/intent";
import { ReassessmentReport } from "./reassessment-report";
import { TcpSimulation } from "./tcp-simulation";
import { isMisconceptionModel } from "./tcp-curves";
import { ClassroomDashboard } from "./classroom-dashboard";
import { ApiError } from "@/lib/api/client";
import { sessionCode, sessionsApi } from "@/lib/api/sessions";
import { joiningUrl, removeTeacherToken, temporarySession, useStoredToken } from "./browser-session";
import { card, Countdown, field, primary, secondary, SessionError, Workspace } from "./ui";
import { TeacherCommand } from "./teacher-command";
import { TeachingSummary } from "./teaching-summary";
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
    <section className={`${card} join-ticket`}>
      <h2 className="text-xl font-semibold">Invite students</h2>
      <p>Ask students to scan the QR code or enter the classroom code.</p>
      <p className="text-sm font-semibold">Classroom code <strong data-testid="session-code" className="session-code block">{code}</strong></p>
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
  const [historical, setHistorical] = useState(false);
  const request = useCallback(async (signal: AbortSignal) => {
    const server = await sessionsApi.teacher(code, token!, signal);
    const current = server.round_state.round_id;
    const selected = historical && server.parent_round_id ? server.parent_round_id : current;
    const [dashboard, comparison] = await Promise.all([
      dashboardApi.get(code, selected, token!, signal),
      server.parent_round_id && selected === current ? dashboardApi.comparison(code, current, token!, signal) : null,
    ]);
    return { ...server, round_state: selected === current ? dashboard.state : server.round_state, dashboard, comparison };
  }, [code, token, historical]);
  const { sample, error, refresh } = useSessionPoll(token && sessionCode.test(code) ? request : null);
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
  const [simulationOpen, setSimulationOpen] = useState(false);
  const [simulationProposal, setSimulationProposal] = useState<Partial<SimulationConfig> | null>(null);
  const [acknowledgement, setAcknowledgement] = useState("");
  const [reassessment, setReassessment] = useState<{ ids: string[]; duration: number } | null>(null);
  const operation = useRef<{ key: string; id: string } | null>(null);
  const map = useRef<HTMLDivElement>(null);
  const simulationPanel = useRef<HTMLDivElement>(null);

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
  const displayed = sample?.data.dashboard;
  const config = sample?.data.simulation;
  const reviewingHistory = Boolean(state && displayed && state.round_id !== displayed.state.round_id);

  function openSimulation(concept?: string) {
    if (concept) setFocus(concept);
    setSimulationOpen(true);
    requestAnimationFrame(() => simulationPanel.current?.scrollIntoView({ block: "nearest" }));
  }

  function previewReassessment(intent?: TeacherIntent) {
    if (!state || state.kind !== "INITIAL" || state.status !== "COMPLETE" || !displayed) return;
    const recommendations = displayed.recommendations.flatMap((item) => item.reassessment_concept_ids);
    const selected = recommendations.includes(focus) ? focus : recommendations[0];
    setReassessment((previous) => ({
      ids: intent?.concept_ids.length ? intent.concept_ids : previous?.ids ?? (selected ? [selected] : []),
      duration: intent?.duration_seconds ?? previous?.duration ?? 60,
    }));
  }

  async function updateSimulation() {
    if (!token || !simulationProposal || acting.current || interpreting) return;
    acting.current = true;
    setBusy(true);
    setActionError(null);
    try {
      const result = await sessionsApi.simulation(code, token, simulationProposal);
      setSimulationProposal(null);
      setAcknowledgement(`Threshold ${result.threshold} segments. Incorrect curve ${result.show_misconception ? "visible" : "hidden"}.`);
      refresh();
    } catch (reason) {
      setActionError(reason);
    } finally {
      acting.current = false;
      setBusy(false);
    }
  }

  async function createReassessment() {
    if (!token || !state || !reassessment?.ids.length || acting.current || interpreting) return;
    const concept_ids = [...reassessment.ids].sort();
    const duration_seconds = reassessment.duration;
    const key = JSON.stringify({ round: state.round_id, concept_ids, duration_seconds });
    if (operation.current?.key !== key) operation.current = { key, id: crypto.randomUUID() };
    acting.current = true;
    setBusy(true);
    setActionError(null);
    try {
      await sessionsApi.reassess(code, state.round_id, token, {
        concept_ids, duration_seconds, operation_id: operation.current.id,
      });
      setReassessment(null);
      setHistorical(false);
      setStartProposal(false);
      setPlan(null);
      setSimulationOpen(false);
      setSimulationProposal(null);
      setAcknowledgement("");
      setFocus("");
      refresh();
    } catch (reason) {
      setActionError(reason);
    } finally {
      acting.current = false;
      setBusy(false);
    }
  }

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
    if (!displayed || !token || planning.current) return;
    planning.current = true;
    setPlanBusy(true);
    setPlanError(null);
    try {
      setPlan(await dashboardApi.plan(code, displayed.state.round_id, token, budget, concept));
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
    <Workspace title="Teacher session" variant="teacher">
      {!!error && !terminal && sample && <p role="status">Connection interrupted. Showing the last received session state.</p>}
      <SessionError error={error} retry={terminal ? undefined : refresh} />
      {!state && !error && <p role="status">Loading classroom session…</p>}
      {terminal && <Link href="/teacher/new" className="underline">Create an assessment</Link>}
      {sample && state && !terminal && (
        <>
          <div className="session-top">
          {state.status !== "COMPLETE" && <Invitation code={code} />}
          <section className={`${card} session-live space-y-4`}>
            <h2 className="text-xl font-semibold">{sample.data.approved_graph.title}</h2>
            <p role="status" className="status-chip font-semibold">
              {state.status === "LOBBY" ? "Lobby open" : state.status === "ACTIVE" ? "Assessment in progress"
                : displayed?.state.finalizing ? "Finalizing responses" : "Assessment complete"}
            </p>
            {temporarySession("teacher", code) && <p role="status">Browser storage is unavailable. Keep this tab open to manage the room.</p>}
            <p data-testid="participant-count">Participants joined <strong>{state.joined_count}</strong></p>
            {displayed && <p className="text-sm">{displayed.state.submitted_attempt_count} confirmed turns · {state.completed_count} completed</p>}
            <p>{sample.data.approved_graph.concepts.filter((item) => (state.kind === "INITIAL" ? sample.data.approved_graph.objective_ids : state.focus_concept_ids).includes(item.id)).map((item) => item.label).join(" · ")}</p>
            {state.expected_size !== null && <p>Expected classroom size {state.expected_size}</p>}
            {state.kind === "REASSESS" && <p>Follow-up assessment · Round {state.number}</p>}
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
            </div>
          </section>
          </div>
          <section aria-label="Session management" className="flex flex-col items-start gap-2 border-b border-slate-200 pb-3">
            <button type="button" className={secondary} disabled={busy || interpreting} onClick={() => setConfirmDelete(true)}>Delete session</button>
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
          {sample.data.parent_round_id && (
            <nav aria-label="Assessment round history" className="flex flex-wrap gap-2">
              <button className={secondary} type="button" aria-pressed={!reviewingHistory} disabled={planBusy}
                onClick={() => { setHistorical(false); setPlan(null); setFocus(""); }}>Follow-up assessment map</button>
              <button className={secondary} type="button" aria-pressed={reviewingHistory} disabled={planBusy}
                onClick={() => { setHistorical(true); setPlan(null); setFocus(""); }}>Initial assessment map</button>
            </nav>
          )}
          <div ref={map}>
            <ClassroomDashboard graph={sample.data.approved_graph} data={sample.data.dashboard}
              focus={focus} onFocus={setFocus} />
          </div>
          {sample.data.comparison && <ReassessmentReport result={sample.data.comparison} graph={sample.data.approved_graph} />}
          {state.kind === "INITIAL" && state.status === "COMPLETE" && !sample.data.dashboard.state.finalizing && (
            <section className={`${card} space-y-3`}>
              <h2 className="text-xl font-semibold">Follow-up check</h2>
              {!reassessment ? <button className={secondary} type="button" onClick={() => previewReassessment()}>
                Check understanding again
              </button> : (
                <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); void createReassessment(); }}>
                  <p>{sample.data.approved_graph.title}. New approved questions will test the selected concepts.</p>
                  <p>{state.joined_count} joined the initial round and can choose to return.</p>
                  <fieldset className="space-y-2">
                    <legend className="font-semibold">Focus concepts</legend>
                    {sample.data.dashboard.concepts.map((concept) => {
                      const clusters = sample.data.dashboard.clusters.filter((item) => item.concept_id === concept.concept_id);
                      const recommended = sample.data.dashboard.recommendations[0]?.reassessment_concept_ids.includes(concept.concept_id);
                      return <label key={concept.concept_id} className="flex items-start gap-2">
                        <input type="checkbox" checked={reassessment.ids.includes(concept.concept_id)}
                          onChange={(event) => {
                            const checked = event.target.checked;
                            setReassessment((previous) => previous && ({ ...previous, ids: checked
                              ? [...previous.ids, concept.concept_id] : previous.ids.filter((id) => id !== concept.concept_id) }));
                          }} />
                        <span>{concept.label}{recommended ? " · Recommended" : ""}
                          {clusters.map((cluster) => <small className="block" key={cluster.misconception_id}>
                            {cluster.description} · {cluster.count} participants
                          </small>)}
                        </span>
                      </label>;
                    })}
                  </fieldset>
                  {!reassessment.ids.length && <p>Choose a concept for the follow-up check.</p>}
                  <label>Follow-up duration (seconds)
                    <input className={field} type="number" required min={30} max={300} value={reassessment.duration || ""}
                      onChange={(event) => {
                        const duration = Number(event.target.value);
                        setReassessment((previous) => previous && ({ ...previous, duration }));
                      }} />
                  </label>
                  <div className="flex flex-wrap gap-2">
                    <button className={primary} disabled={busy || interpreting || !reassessment.ids.length} type="submit">Confirm and create follow-up lobby</button>
                    <button className={secondary} type="button" disabled={busy} onClick={() => setReassessment(null)}>Cancel</button>
                  </div>
                  <SessionError error={actionError} />
                </form>
              )}
            </section>
          )}
          <section className={`${card} space-y-3`}>
              <h2 className="text-xl font-semibold">Teaching support</h2>
              <TeacherCommand scope={{ purpose: "TEACHER_DRAFT", language: "en", code, token, round_id: state.round_id }}
                disabled={busy} onBusy={setInterpreting}
                onIntent={async (intent) => {
                  setStartProposal(intent?.action === "START_ROUND");
                  setSimulationProposal(null);
                  if (intent?.action === "OPEN_SIMULATION" && config) openSimulation(intent.concept_ids[0]);
                  if (intent?.action === "UPDATE_SIMULATION" && config) {
                    openSimulation();
                    setSimulationProposal({
                      ...(intent.threshold !== null ? { threshold: intent.threshold } : {}),
                      ...(intent.show_misconception !== null ? { show_misconception: intent.show_misconception } : {}),
                    });
                  }
                  if (intent?.action === "START_REASSESSMENT") previewReassessment(intent);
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
              {config && <button type="button" className={secondary} onClick={() => openSimulation()}>Open TCP simulation</button>}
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
              {displayed && <TeachingSummary key={displayed.state.round_id}
                code={code} roundId={displayed.state.round_id} token={token} minutes={minutes} />}
              {planBusy && <p role="status">Preparing the teaching plan…</p>}
              {plan && (
                <div className="space-y-3" role="region" aria-label="Teaching plan">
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
                      {config && sample.data.dashboard.clusters.some((cluster) => item.concept_ids.includes(cluster.concept_id)
                        && isMisconceptionModel(cluster.misconception_id)) && (
                        <button type="button" className={secondary} onClick={() => openSimulation(item.concept_ids[0])}>Demonstrate this finding</button>
                      )}
                      {item.analogy && <p>{item.analogy}</p>}
                      <ul className="list-disc pl-5">{item.steps.map((step) => <li key={step}>{step}</li>)}</ul>
                      {item.demonstration && !item.steps.includes(item.demonstration) && <p>Demonstration · {item.demonstration}</p>}
                    </li>
                  ))}</ol>
                  {!!plan.reassessment_minutes && <p>Reserve {plan.reassessment_minutes} minute for a brief follow-up check.</p>}
                </div>
              )}
            </section>
          {simulationOpen && config && (
            <div ref={simulationPanel} className="min-w-0 space-y-3">
              <TcpSimulation config={config} dashboard={sample.data.dashboard} focus={focus}
                disabled={busy || interpreting} onUpdate={(patch) => { setAcknowledgement(""); setSimulationProposal(patch); }}
                onClose={() => { setSimulationOpen(false); setSimulationProposal(null); map.current?.scrollIntoView({ block: "start" }); }} />
              {simulationProposal && (
                <section className={`${card} space-y-2`}>
                  <p>Apply threshold {simulationProposal.threshold ?? config.threshold} segments with the incorrect curve
                    {" "}{(simulationProposal.show_misconception ?? config.show_misconception) ? "visible" : "hidden"}?</p>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" className={primary} disabled={busy || interpreting} onClick={() => void updateSimulation()}>Confirm simulation changes</button>
                    <button type="button" className={secondary} disabled={busy} onClick={() => setSimulationProposal(null)}>Dismiss simulation changes</button>
                  </div>
                  <SessionError error={actionError} />
                </section>
              )}
              {acknowledgement && <p role="status">{acknowledgement}</p>}
            </div>
          )}
        </>
      )}
    </Workspace>
  );
}
