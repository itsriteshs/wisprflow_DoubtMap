"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import QRCode from "qrcode";
import { ApiError } from "@/lib/api/client";
import { sessionCode, sessionsApi } from "@/lib/api/sessions";
import { joiningUrl, removeTeacherToken, useStoredToken } from "./browser-session";
import { card, ConceptGraph, Countdown, primary, secondary, SessionError, Workspace } from "./ui";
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
  const request = useCallback((signal: AbortSignal) => sessionsApi.teacher(code, token!, signal), [code, token]);
  const { sample, error, refresh } = useSessionPoll(token && sessionCode.test(code) ? request : null);
  const [actionError, setActionError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const acting = useRef(false);
  const [interpreting, setInterpreting] = useState(false);
  const [startProposal, setStartProposal] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleted, setDeleted] = useState(false);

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
            <ConceptGraph graph={sample.data.approved_graph} />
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
          {state.status === "LOBBY" && (
            <section className={`${card} space-y-3`}>
              <h2 className="text-xl font-semibold">Assessment command</h2>
              <TeacherCommand scope={{ purpose: "TEACHER_DRAFT", language: "en", code, token, round_id: state.round_id }}
                disabled={busy} onBusy={setInterpreting}
                onIntent={(intent) => setStartProposal(intent?.action === "START_ROUND")}
                title="Confirmed assessment instruction" />
              {startProposal && (
                <div className="flex gap-2">
                  <button type="button" className={primary} disabled={busy || interpreting}
                    onClick={() => act("start")}>Confirm and start timer</button>
                  <button type="button" className={secondary} disabled={busy || interpreting}
                    onClick={() => setStartProposal(false)}>Dismiss</button>
                </div>
              )}
            </section>
          )}
        </>
      )}
    </Workspace>
  );
}
