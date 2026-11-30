"use client";

import { useEffect, useState } from "react";
import { classroomConversation, recapLabels } from "@/lib/api/conversation";
import { SessionError } from "./ui";

export function StudentRecap({ code, roundId, token, language }: {
  code: string; roundId: string; token: string; language: string;
}) {
  const [recap, setRecap] = useState<Awaited<ReturnType<ReturnType<typeof classroomConversation>["recap"]>>>();
  const [error, setError] = useState<unknown>();
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const api = classroomConversation(code, roundId, token);
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const result = await api.recap(controller.signal);
        if (controller.signal.aborted) return;
        setRecap(result);
        setError(null);
        if (result.status !== "READY") timer = setTimeout(load, 1_400);
      } catch (reason) {
        if (!controller.signal.aborted) setError(reason);
      }
    }
    void load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [code, roundId, token, retry]);
  const classified = recap?.concepts.some((item) => ["UNDERSTOOD", "MISCONCEPTION"].includes(item.status));
  return <section className="space-y-2 rounded-lg border border-slate-200 p-4" aria-label="Private learning recap">
    <h2 className="font-semibold">Your private learning recap</h2>
    <SessionError error={error} retry={() => setRetry((count) => count + 1)} />
    {!error && recap?.status !== "READY" && <p role="status">Your recap will be ready when response checking finishes.</p>}
    {recap?.status === "READY" && <>
      {!classified && <p>We need more evidence to draw a conclusion. A follow-up check can help.</p>}
      {language !== "en" && classified && <p className="voice-note">The approved explanations are shown in English.</p>}
      <ul className="space-y-3">
        {recap.concepts.map((item) => <li key={item.concept_id}>
          <p><strong>{item.label}</strong> · {recapLabels[item.status]}</p>
          {item.explanation && <p>{item.explanation}</p>}
          {item.example && <p>{item.example}</p>}
        </li>)}
      </ul>
    </>}
  </section>;
}
