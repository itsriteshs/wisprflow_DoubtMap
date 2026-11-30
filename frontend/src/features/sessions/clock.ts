export type RoundTiming = { serverNow: number; deadline: number; measuredAt: number };

export function roundTiming(serverNow: string, deadline: string, sentAt: number, receivedAt: number): RoundTiming {
  return {
    serverNow: Date.parse(serverNow),
    deadline: Date.parse(deadline),
    measuredAt: sentAt + (receivedAt - sentAt) / 2,
  };
}

export function remainingSeconds(timing: RoundTiming, now: number): number {
  const estimatedServerTime = timing.serverNow + Math.max(0, now - timing.measuredAt);
  return Math.max(0, Math.ceil((timing.deadline - estimatedServerTime) / 1000));
}
