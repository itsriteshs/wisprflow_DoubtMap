"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { dashboardApi, type TeachingSummary as Summary } from "@/lib/api/dashboard";
import { secondary, SessionError } from "./ui";

export function TeachingSummary({ code, roundId, token, minutes }: {
  code: string; roundId: string; token: string; minutes: number;
}) {
  const [available, setAvailable] = useState(false);
  const [working, setWorking] = useState(false);
  const [reply, setReply] = useState<{ minutes: number; summary: Summary }>();
  const [error, setError] = useState<unknown>();
  useEffect(() => {
    const controller = new AbortController();
    void api.capabilities(controller.signal).then((result) => {
      if (!controller.signal.aborted) setAvailable(result.gemini_synthesis === true);
    }).catch(() => {});
    return () => controller.abort();
  }, []);

  async function prepare() {
    if (working || !Number.isInteger(minutes) || minutes < 1 || minutes > 15) return;
    setError(null);
    setReply(undefined);
    setWorking(true);
    try {
      setReply({ minutes, summary: await dashboardApi.synthesis(code, roundId, token, minutes) });
    } catch (reason) {
      setError(reason);
    } finally {
      setWorking(false);
    }
  }

  if (!available) return null;
  const summary = reply?.minutes === minutes ? reply.summary : undefined;
  return <section className="space-y-2" aria-label="Gemini teaching summary">
    <button type="button" className={secondary} disabled={working || minutes < 1 || minutes > 15}
      onClick={() => void prepare()}>{working ? "Preparing summary…" : "Use Gemini with aggregate evidence"}</button>
    <p className="text-sm">Shares supported classroom counts and approved teaching actions only.</p>
    <SessionError error={error} retry={() => void prepare()} />
    {summary?.status === "LIMITED" && <p role="status">Gemini needs a finding supported by several participants. The classroom teaching plan is available.</p>}
    {summary?.status === "READY" && <div className="space-y-2">
      <h3 className="font-semibold">Gemini teaching summary</h3>
      <p>{summary.opening}</p>
      <ol className="list-decimal space-y-2 pl-5">{summary.actions.map((action) => <li key={action.intervention_id}>
        <p>{action.explanation}</p>
        <p className="text-sm">{action.affected_count} participants supported this finding · {action.estimated_minutes} min</p>
      </li>)}</ol>
    </div>}
  </section>;
}
