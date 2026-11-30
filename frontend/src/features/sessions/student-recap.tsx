"use client";

import { useEffect, useState } from "react";
import { classroomConversation, recapLabels, type Recap } from "@/lib/api/conversation";
import { SessionError } from "./ui";

type RecapState =
  | { phase: "LOADING" | "FINALIZING" }
  | { phase: "ERROR"; error: unknown }
  | { phase: "READY"; recap: Recap };

export function StudentRecap({ code, roundId, token, language }: {
  code: string; roundId: string; token: string; language: string;
}) {
  const [state, setState] = useState<RecapState>({ phase: "LOADING" });
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const api = classroomConversation(code, roundId, token);
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const result = await api.recap(controller.signal);
        if (controller.signal.aborted) return;
        if (result.status === "READY") {
          setState({ phase: "READY", recap: result });
        } else {
          setState({ phase: "FINALIZING" });
          timer = setTimeout(load, 1_400);
        }
      } catch (reason) {
        if (!controller.signal.aborted) setState({ phase: "ERROR", error: reason });
      }
    }
    void load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [code, roundId, token, retry]);
  const recap = state.phase === "READY" ? state.recap : null;
  const classified = recap?.concepts.some((item) => ["UNDERSTOOD", "PARTIALLY_UNDERSTOOD", "MISCONCEPTION"].includes(item.status));
  return <section className="space-y-3 rounded-lg border border-slate-200 p-4" aria-label="Private learning recap">
    <h2 className="font-semibold">Your private learning recap</h2>
    {state.phase === "ERROR" && <SessionError error={state.error} retry={() => {
      setState({ phase: "LOADING" });
      setRetry((count) => count + 1);
    }} />}
    {state.phase === "LOADING" && <p role="status">Loading your learning recap…</p>}
    {state.phase === "FINALIZING" && <p role="status">Your responses are still being analyzed.</p>}
    {recap && <>
      <p role="status">Your learning recap is ready.</p>
      <p>{recap.answered_questions ?? 0} confirmed question turns{recap.reflection_answered ? " · Reflection submitted" : ""}</p>
      {!!recap.unresolved_checks && <p>{recap.unresolved_checks} submitted responses could not be checked.</p>}
      {!classified && <p>No confirmed learning finding yet. The explanations below are general review material.</p>}
      {language !== "en" && <p className="voice-note">Approved explanations may be shown in English.</p>}
      <ul className="space-y-3">
        {recap.concepts.map((item) => <li key={item.concept_id} className="space-y-1 border-t border-slate-200 pt-3">
          <p><strong>{item.label}</strong> · {recapLabels[item.status]}{item.tentative ? " · Tentative" : ""}</p>
          {item.excerpt && <blockquote className="transcript-card">“{item.excerpt}”</blockquote>}
          {item.demonstrated && <p><strong>Demonstrated</strong> {item.demonstrated}</p>}
          {item.missing && <p><strong>Review</strong> {item.missing}</p>}
          {item.explanation && <p>{item.explanation}</p>}
          {item.example && <p><strong>Example</strong> {item.example}</p>}
          {item.next_step && <p><strong>Try next</strong> {item.next_step}</p>}
        </li>)}
      </ul>
    </>}
  </section>;
}
