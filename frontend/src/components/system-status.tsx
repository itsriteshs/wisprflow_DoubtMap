"use client";

import { useEffect, useState } from "react";
import { ApiError, api, type Capabilities, type Health } from "@/lib/api/client";

const providerLabels = {
  AVAILABLE: "Configured",
  KEY_NOT_SET: "Key missing",
  DISABLED: "Disabled",
  UNAVAILABLE: "Unavailable",
};

type Checks = [PromiseSettledResult<Health>, PromiseSettledResult<Capabilities>];

function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.requestId ? `${error.message} Request ID ${error.requestId}.` : error.message;
  }
  return "Could not load status. Try again.";
}

export function SystemStatus() {
  const [checks, setChecks] = useState<Checks | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    Promise.allSettled([api.health(request.signal), api.capabilities(request.signal)])
      .then((result) => {
        if (!request.signal.aborted) setChecks(result);
      });
    return () => request.abort();
  }, [attempt]);

  const [health, capabilities] = checks ?? [];

  return (
    <section aria-labelledby="system-status" className="system-status">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="system-status" className="text-lg font-semibold">System status</h2>
        <button
          type="button"
          disabled={!checks}
          onClick={() => { setChecks(null); setAttempt((previous) => previous + 1); }}
          className="button-secondary"
        >
          Check again
        </button>
      </div>
      <div role="status" aria-atomic="true" className="mt-3 text-sm text-slate-700">
        {!health || !capabilities ? <p>Checking backend and provider status…</p> : (
          <dl className="space-y-2">
            <div>
              <dt className="inline font-semibold">Backend</dt>{" "}
              <dd className="inline">
                {health.status === "rejected" ? describeError(health.reason)
                  : health.value.db === "ok" ? "Connected · Database ready"
                  : "Connected · Database unavailable"}
              </dd>
            </div>
            {capabilities.status === "fulfilled" ? (
              <>
                <div><dt className="inline font-semibold">Provider mode</dt>{" "}
                  <dd className="inline">{capabilities.value.mode}</dd></div>
                <div><dt className="inline font-semibold">Speech-to-text</dt>{" "}
                  <dd className="inline">{capabilities.value.stt_verified === true ? "Verified this run"
                    : providerLabels[capabilities.value.stt]}</dd></div>
                <div><dt className="inline font-semibold">Reasoning</dt>{" "}
                  <dd className="inline">{capabilities.value.reasoning_last_success_at
                    ? `Last checked ${new Date(capabilities.value.reasoning_last_success_at).toLocaleTimeString()}`
                    : providerLabels[capabilities.value.reasoner]}</dd></div>
                <div><dt className="inline font-semibold">Read-aloud</dt>{" "}
                  <dd className="inline">Device-dependent</dd></div>
                <div><dt className="inline font-semibold">Classroom workflows</dt>{" "}
                  <dd className="inline">{capabilities.value.voice_access === "PUBLIC" ? "Voice and text are available without an access code." : "Classroom checks accept text. Voice access depends on server configuration."}</dd></div>
              </>
            ) : (
              <div><dt className="inline font-semibold">Provider status</dt>{" "}
                <dd className="inline">{describeError(capabilities.reason)}</dd></div>
            )}
          </dl>
        )}
      </div>
    </section>
  );
}
