import assert from "node:assert/strict";
import test from "node:test";
import { conceptLayout, observedRate } from "../src/features/sessions/concept-layout.ts";

test("approved prerequisites point forward and the layout is stable", () => {
  const graph = {
    concepts: [{ id: "c", label: "C" }, { id: "b", label: "B" }, { id: "a", label: "A" }],
    edges: [{ from: "b", to: "c" }, { from: "a", to: "b" }],
  };
  const layout = conceptLayout(graph);
  const positions = new Map(layout.map((item) => [item.id, item.position.x]));
  assert.ok(positions.get("a") < positions.get("b"));
  assert.ok(positions.get("b") < positions.get("c"));
  assert.deepEqual(conceptLayout(graph), layout);
});

test("a null denominator has explicit limited evidence copy", () => {
  assert.equal(observedRate(null), "No classified responses");
  assert.equal(observedRate(0), "0% observed misconception rate");
  assert.equal(observedRate(10 / 15), "66.7% observed misconception rate");
});
