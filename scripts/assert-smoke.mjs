import assert from "node:assert/strict";

const origin = "http://127.0.0.1:3000";

async function request(path, status, options) {
  const response = await fetch(`${origin}/api/v1/${path}`, options);
  assert.equal(response.status, status, path);
  assert.match(response.headers.get("content-type"), /^application\/json/);
  assert.equal(response.headers.get("cache-control"), "no-store");
  return response;
}

const health = await request("health", 200, { headers: { "X-Request-ID": "compose-smoke" } });
assert.equal(health.headers.get("x-request-id"), "compose-smoke");
assert.equal(health.headers.get("x-content-type-options"), "nosniff");
assert.equal(health.headers.get("referrer-policy"), "no-referrer");
assert.match(health.headers.get("permissions-policy") ?? "", /microphone=\(self\)/);
assert.deepEqual(await health.json(), { status: "ok", db: "ok" });

const capabilities = await request("capabilities", 200).then((response) => response.json());
assert.deepEqual(capabilities, {
  mode: "KEYLESS",
  stt: "DISABLED",
  reasoner: "DISABLED",
  topic_generation: "UNAVAILABLE",
  tts: "CLIENT_DEPENDENT",
  limits: {
    max_concurrent: 2,
    max_requests_per_minute: 15,
    max_requests_per_day: 150,
    timeout_seconds: 12,
  },
});

const topics = await request("topics", 200).then((response) => response.json());
assert.deepEqual(topics.map(({ id }) => id).sort(), ["newton_laws_of_motion", "tcp_congestion_control"]);
assert.equal(topics.find(({ id }) => id === "tcp_congestion_control").title, "TCP congestion control");
assert.ok(topics.every(({ concepts }) => concepts.length === 5));

const missing = await request("phase-00-missing", 404);
const error = await missing.json();
assert.equal(error.error.code, "NOT_FOUND");
assert.equal(error.request_id, missing.headers.get("x-request-id"));

const wrongMethod = await request("health", 405, { method: "POST" });
assert.match(wrongMethod.headers.get("allow"), /GET/);
assert.equal((await wrongMethod.json()).error.code, "METHOD_NOT_ALLOWED");
console.log("Proxied health, keyless capabilities, topics and API errors verified.");
