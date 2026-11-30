import assert from "node:assert/strict";
import { test } from "node:test";
import { joiningUrl, makeToken } from "../src/features/sessions/browser-session.ts";
import { remainingSeconds, roundTiming } from "../src/features/sessions/clock.ts";

test("joining URL uses the browser origin and only the student code", () => {
  assert.equal(joiningUrl("https://classroom.example", "ABCD2345"), "https://classroom.example/student/ABCD2345");
  assert.equal(joiningUrl("http://localhost:3000", "ABCD2345"), "http://localhost:3000/student/ABCD2345");
  assert.throws(() => joiningUrl("https://classroom.example/path", "ABCD2345"));
  assert.throws(() => joiningUrl("https://classroom.example", "../admin"));
});

test("capabilities carry role-specific prefixes and 256 random bits", () => {
  const teacher = makeToken("teacher");
  const student = makeToken("student");
  assert.match(teacher, /^t_[a-f0-9]{64}$/);
  assert.match(student, /^s_[a-f0-9]{64}$/);
  assert.notEqual(teacher.slice(2), student.slice(2));
});

test("countdown tracks server time across synchronization and clamps at zero", () => {
  const first = roundTiming("2026-11-29T00:00:00Z", "2026-11-29T00:02:00Z", 100, 300);
  assert.equal(remainingSeconds(first, 300), 120);
  assert.equal(remainingSeconds(first, 5_300), 115);
  const reloaded = roundTiming("2026-11-29T00:00:05Z", "2026-11-29T00:02:00Z", 10, 30);
  assert.equal(remainingSeconds(reloaded, 30), 115);
  assert.equal(remainingSeconds(reloaded, 999_999), 0);
});
