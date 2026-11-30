"use client";

import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { Brand } from "@/components/brand";
import { ApiError } from "@/lib/api/client";
import type { ApprovedGraph } from "@/lib/api/sessions";
import { remainingSeconds, type RoundTiming } from "./clock";

export const primary = "button-primary";
export const secondary = "button-secondary";
export const field = "app-field";
export const card = "app-card";

export function Workspace({ title, children, variant = "default" }: {
  title: string; children: ReactNode; variant?: "default" | "teacher" | "student" | "join";
}) {
  return (
    <div className={`workspace workspace-${variant}`}>
      <header className="app-nav"><Brand /></header>
      <main id="main" className="workspace-content">
        <h1 className="workspace-title">{title}</h1>
        {children}
      </main>
    </div>
  );
}

export function SessionError({ error, retry }: { error: unknown; retry?: () => void }) {
  if (!error) return null;
  const message = error instanceof Error ? error.message : "The request failed. Try again.";
  const text = error instanceof TypeError ? "Could not connect. Check your connection and try again."
    : error instanceof Error && error.name === "TimeoutError" ? "The server took too long to respond. Try again."
    : message;
  return (
    <div role="alert" className="app-error space-y-2">
      <p>{text}</p>
      {error instanceof ApiError && error.requestId && <p>Request ID {error.requestId}</p>}
      {retry && <button className={secondary} onClick={retry} type="button">Try again</button>}
    </div>
  );
}

export function Countdown({ timing }: { timing: RoundTiming }) {
  const [now, setNow] = useState(() => performance.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(performance.now()), 250);
    return () => clearInterval(timer);
  }, []);
  const remaining = remainingSeconds(timing, now);
  const display = `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}`;
  return <p>Time remaining <span role="timer" className="timer-value">{display}</span></p>;
}

export function ConceptGraph({ graph }: { graph: ApprovedGraph }) {
  const labels = new Map(graph.concepts.map((concept) => [concept.id, concept.label]));
  return (
    <div className="space-y-3">
      <ul className="list-disc space-y-1 pl-5">
        {graph.concepts.map((concept) => (
          <li key={concept.id}>
            {concept.label} <span className="text-sm text-slate-600">
              ({graph.objective_ids.includes(concept.id) ? "objective" : "prerequisite"})
            </span>
          </li>
        ))}
      </ul>
      {graph.edges.length > 0 && (
        <ul className="space-y-1 border-l-2 border-[var(--border-strong)] pl-3 text-sm" aria-label="Prerequisite relationships">
          {graph.edges.map(({ from, to }) => <li key={`${from}:${to}`}>{labels.get(from)} → {labels.get(to)}</li>)}
        </ul>
      )}
    </div>
  );
}
