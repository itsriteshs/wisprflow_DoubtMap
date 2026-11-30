import assert from "node:assert/strict";
import { once } from "node:events";
import { createServer } from "node:http";
import { test } from "node:test";
import { proxyApi } from "../src/lib/api/proxy.ts";

async function withUpstream(handler, check) {
  const server = createServer(handler);
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  const previous = process.env.BACKEND_INTERNAL_URL;
  process.env.BACKEND_INTERNAL_URL = `http://127.0.0.1:${server.address().port}`;
  try {
    await check();
  } finally {
    if (previous === undefined) delete process.env.BACKEND_INTERNAL_URL;
    else process.env.BACKEND_INTERNAL_URL = previous;
    await new Promise((resolve) => server.close(resolve));
  }
}

test("proxy preserves multipart bytes, query, method and allowed headers", async () => {
  const form = new FormData();
  form.set("audio", new Blob([Uint8Array.of(0, 10, 13, 255)], { type: "audio/webm" }), "test.webm");
  const request = new Request("http://localhost/api/v1/voice/transcribe?purpose=teacher%20draft", {
    method: "POST",
    headers: {
      authorization: "Bearer test-only",
      "idempotency-key": "test-operation",
      "x-request-id": "test-request",
      cookie: "local-only=test",
    },
    body: form,
  });
  const expectedBody = Buffer.from(await request.clone().arrayBuffer());
  let received;
  await withUpstream(async (incoming, response) => {
    const chunks = [];
    for await (const chunk of incoming) chunks.push(chunk);
    received = { method: incoming.method, url: incoming.url, headers: incoming.headers, body: Buffer.concat(chunks) };
    response.writeHead(429, {
      "content-type": "application/json",
      "retry-after": "4",
      "x-request-id": "test-request",
      "set-cookie": "internal-only=test",
    });
    response.end('{"test":"upstream"}');
  }, async () => {
    const response = await proxyApi(request);
    assert.equal(response.status, 429);
    assert.equal(response.headers.get("retry-after"), "4");
    assert.equal(response.headers.get("x-request-id"), "test-request");
    assert.equal(response.headers.get("set-cookie"), null);
    assert.deepEqual(await response.json(), { test: "upstream" });
    assert.equal(received.method, "POST");
    assert.equal(received.url, "/api/v1/voice/transcribe?purpose=teacher%20draft");
    assert.equal(received.headers["content-type"], request.headers.get("content-type"));
    assert.equal(received.headers.authorization, "Bearer test-only");
    assert.equal(received.headers["idempotency-key"], "test-operation");
    assert.equal(received.headers.cookie, undefined);
    assert.deepEqual(received.body, expectedBody);
  });
});

test("proxy limits streamed request size even without Content-Length", async () => {
  let reachedUpstream = false;
  await withUpstream((_incoming, response) => {
    reachedUpstream = true;
    response.end();
  }, async () => {
    const tooLarge = new ReadableStream({
      start(controller) {
        controller.enqueue(new Uint8Array(8 * 1024 * 1024));
        controller.enqueue(new Uint8Array(1));
        controller.close();
      },
    });
    const request = new Request("http://localhost/api/v1/voice/transcribe", {
      method: "POST", body: tooLarge, duplex: "half",
    });
    const response = await proxyApi(request);
    assert.equal(response.status, 413);
    assert.equal((await response.json()).error.code, "PAYLOAD_TOO_LARGE");
    assert.equal(reachedUpstream, false);
  });
});

test("proxy preserves a redirect status without following or exposing its Location", async () => {
  const paths = [];
  await withUpstream((incoming, response) => {
    paths.push(incoming.url);
    response.writeHead(307, { location: "http://backend:8000/non-public" });
    response.end();
  }, async () => {
    const response = await proxyApi(new Request("http://localhost/api/v1/topics"));
    assert.equal(response.status, 307);
    assert.equal(response.headers.get("location"), null);
    await response.text();
    assert.deepEqual(paths, ["/api/v1/topics"]);
  });
});

test("invite-bearing inference rejects mismatched authority before reaching the backend", async () => {
  for (const path of ["/voice/transcribe", "/teacher/intent", "/sessions/ROOMCODE/rounds/test/assignments/answer-id/answer"]) {
    const request = new Request(`https://class.example/api/v1${path}`, {
      method: "POST", headers: { origin: "http://localhost:3000", "x-voice-invite": "test-only" },
    });
    const response = await proxyApi(request);
    assert.equal(response.status, 403);
    assert.equal((await response.json()).error.code, "VOICE_ORIGIN_DENIED");
  }
});
