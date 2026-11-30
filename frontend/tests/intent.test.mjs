import assert from "node:assert/strict";
import test from "node:test";
import { updateDraft } from "../src/features/sessions/draft-intent.ts";

test("duration-only intent preserves the current topic and objectives", () => {
  const draft = { topic_id: "tcp_congestion_control", concept_ids: ["slow_start", "avoidance"], duration_seconds: 120 };
  const intent = {
    action: "MODIFY_DRAFT", topic_id: null, concept_ids: [], duration_seconds: 180,
    minutes: null, threshold: null, show_misconception: null, message: "Review the updated draft.",
  };

  assert.deepEqual(updateDraft(draft, intent), { ...draft, duration_seconds: 180 });
});
