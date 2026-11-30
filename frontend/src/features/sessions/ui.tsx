"use client";

import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import Link from "next/link";
import { ApiError } from "@/lib/api/client";
import type { ApprovedGraph } from "@/lib/api/sessions";
import { remainingSeconds, type RoundTiming } from "./clock";

export const primary = "rounded-md bg-emerald-800 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50";
export const secondary = "rounded-md border border-slate-300 px-4 py-2 text-sm font-semibold disabled:opacity-50";
export const field = "w-full rounded-md border border-slate-400 bg-white px-3 py-2";
export const card = "rounded-xl border border-slate-200 bg-white p-5 sm:p-6";

export function Workspace({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="mx-auto max-w-3xl space-y-5 px-5 py-8 sm:px-10">
      <Link href="/" className="text-sm font-semibold text-emerald-800 underline">DoubtMap home</Link>
      <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
      {children}
    </main>
  );
}

export function SessionError({ error, retry }: { error: unknown; retry?: () => void }) {
  if (!error) return null;
  const message = error instanceof Error ? error.message : "The request failed. Try again.";
  const text = error instanceof TypeError ? "Could not connect. Check your connection and try again."
    : error instanceof Error && error.name === "TimeoutError" ? "The server took too long to respond. Try again."
    : message;
  return (
    <div role="alert" className="space-y-2 rounded-md bg-amber-50 p-3 text-sm text-amber-950">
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
  return <p>Time remaining <span role="timer" className="ml-2 font-mono text-xl">{display}</span></p>;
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
        <ul className="space-y-1 border-l-2 border-emerald-200 pl-3 text-sm" aria-label="Prerequisite relationships">
          {graph.edges.map(({ from, to }) => <li key={`${from}:${to}`}>{labels.get(from)} → {labels.get(to)}</li>)}
        </ul>
      )}
    </div>
  );
}
