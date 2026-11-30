export const misconceptionModels = {
  SS_LOSS_ONLY: {
    label: "Slow start continues until packet loss",
    explanation: "Reaching the slow-start threshold changes growth even without packet loss.",
  },
  THRESHOLD_CAP: {
    label: "The threshold caps the window",
    explanation: "The threshold changes the growth regime. The window can grow beyond it.",
  },
} as const;

export type MisconceptionModel = keyof typeof misconceptionModels;

export function isMisconceptionModel(value: string): value is MisconceptionModel {
  return Object.hasOwn(misconceptionModels, value);
}

export function tcpCurves(threshold: number, model: MisconceptionModel) {
  if (![4, 8, 16, 32].includes(threshold)) throw new RangeError("Unsupported TCP threshold");
  if (!isMisconceptionModel(model)) throw new RangeError("Unsupported misconception model");
  const points = [{ rtt: 0, correct: 1, incorrect: 1 }];
  for (let rtt = 1; rtt <= 8; rtt++) {
    const { correct, incorrect } = points[rtt - 1];
    points.push({
      rtt,
      correct: correct < threshold ? Math.min(2 * correct, threshold) : correct + 1,
      incorrect: model === "SS_LOSS_ONLY" ? 2 * incorrect : Math.min(2 * incorrect, threshold),
    });
  }
  return points;
}
