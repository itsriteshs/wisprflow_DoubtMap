"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/api/client";
import type { StudentRoundState } from "@/lib/api/sessions";
import { roundTiming, type RoundTiming } from "./clock";

type SessionResponse = { round_state: StudentRoundState };
type Sample<T> = { data: T; timing: RoundTiming | null };

export function useSessionPoll<T extends SessionResponse>(
  request: ((signal: AbortSignal) => Promise<T>) | null,
  stopWhenComplete = false,
) {
  const [sample, setSample] = useState<Sample<T> | null>(null);
  const [error, setError] = useState<unknown>(null);
  const refresh = useRef<() => void>(() => {});

  useEffect(() => {
    if (!request) return;
    const lifetime = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let inFlight = false;
    let queued = false;
    let failures = 0;

    function schedule(delay: number) {
      clearTimeout(timer);
      if (!lifetime.signal.aborted && !document.hidden) timer = setTimeout(poll, delay);
    }

    async function poll() {
      if (lifetime.signal.aborted || document.hidden) return;
      if (inFlight) {
        queued = true;
        return;
      }
      clearTimeout(timer);
      inFlight = true;
      let terminalError = false;
      let finished = false;
      const sentAt = performance.now();
      try {
        const data = await request!(AbortSignal.any([lifetime.signal, AbortSignal.timeout(10_000)]));
        if (lifetime.signal.aborted) return;
        const { server_now, deadline_at, version, round_id } = data.round_state;
        finished = stopWhenComplete && data.round_state.status === "COMPLETE";
        const timing = deadline_at ? roundTiming(server_now, deadline_at, sentAt, performance.now()) : null;
        setSample((previous) => {
          if (previous && previous.data.round_state.round_id === round_id
              && (previous.data.round_state.version > version ||
                (previous.data.round_state.version === version && previous.data.round_state.server_now > server_now))) return previous;
          return { data, timing };
        });
        setError(null);
        failures = 0;
      } catch (reason) {
        if (lifetime.signal.aborted) return;
        failures += 1;
        terminalError = reason instanceof ApiError && [401, 403, 404, 410, 422].includes(reason.status);
        setError(reason);
      } finally {
        inFlight = false;
        if (queued) {
          queued = false;
          schedule(0);
        } else if (!terminalError && !finished) {
          schedule(failures ? Math.min(15_000, 2_000 * 2 ** (failures - 1)) : 2_000);
        }
      }
    }

    refresh.current = () => { void poll(); };
    window.addEventListener("focus", refresh.current);
    document.addEventListener("visibilitychange", refresh.current);
    void poll();
    return () => {
      lifetime.abort();
      clearTimeout(timer);
      window.removeEventListener("focus", refresh.current);
      document.removeEventListener("visibilitychange", refresh.current);
    };
  }, [request, stopWhenComplete]);

  return { sample, error, refresh: useCallback(() => refresh.current(), []) };
}
