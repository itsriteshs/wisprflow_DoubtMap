import assert from "node:assert/strict";
import test from "node:test";
import { confirmedAnswer } from "../src/features/sessions/confirmed-answer.ts";

test("only reviewed or edited responses can become diagnostic evidence", () => {
  const response = { transcript: "  It continues doubling. ", input_mode: "VOICE", transcript_status: "UNCERTAIN" };
  assert.equal(confirmedAnswer(response, 1, "attempt"), null);
  assert.equal(confirmedAnswer({ ...response, transcript: " ", transcript_status: "CONFIRMED" }, 1, "attempt"), null);
  assert.deepEqual(confirmedAnswer({ ...response, transcript_status: "EDITED" }, 1, "attempt"), {
    attempt_id: "attempt", turn_index: 1, transcript: "It continues doubling.",
    input_mode: "VOICE", transcript_status: "EDITED",
  });
});
