import assert from "node:assert/strict";
import test from "node:test";
import { tcpCurves } from "../src/features/sessions/tcp-curves.ts";

for (const [threshold, correct, cap] of [
  [4, [1, 2, 4, 5, 6, 7, 8, 9, 10], [1, 2, 4, 4, 4, 4, 4, 4, 4]],
  [8, [1, 2, 4, 8, 9, 10, 11, 12, 13], [1, 2, 4, 8, 8, 8, 8, 8, 8]],
  [16, [1, 2, 4, 8, 16, 17, 18, 19, 20], [1, 2, 4, 8, 16, 16, 16, 16, 16]],
  [32, [1, 2, 4, 8, 16, 32, 33, 34, 35], [1, 2, 4, 8, 16, 32, 32, 32, 32]],
]) {
  test(`TCP curves use the correct no-loss transitions at threshold ${threshold}`, () => {
    const doubled = tcpCurves(threshold, "SS_LOSS_ONLY");
    const capped = tcpCurves(threshold, "THRESHOLD_CAP");
    assert.deepEqual(doubled.map((point) => point.rtt), [0, 1, 2, 3, 4, 5, 6, 7, 8]);
    assert.deepEqual(doubled.map((point) => point.correct), correct);
    assert.deepEqual(capped.map((point) => point.correct), correct);
    assert.deepEqual(doubled.map((point) => point.incorrect), [1, 2, 4, 8, 16, 32, 64, 128, 256]);
    assert.deepEqual(capped.map((point) => point.incorrect), cap);
  });
}

test("unsupported thresholds and models are rejected", () => {
  for (const threshold of [0, 7, 8.5, -8, "8", null]) {
    assert.throws(() => tcpCurves(threshold, "THRESHOLD_CAP"), RangeError);
  }
  assert.throws(() => tcpCurves(16, "UNKNOWN"), RangeError);
});
