const maxBodyBytes = 8 * 1024 * 1024;
const requestHeaders = ["authorization", "content-type", "idempotency-key", "x-request-id", "accept"];
const responseHeaders = ["content-type", "x-request-id", "retry-after", "allow", "www-authenticate"];

function selectHeaders(source: Headers, allowed: string[]): Headers {
  const headers = new Headers();
  for (const name of allowed) {
    const value = source.get(name);
    if (value !== null) headers.set(name, value);
  }
  return headers;
}

function proxyError(status: number, code: string, message: string): Response {
  const requestId = crypto.randomUUID();
  return Response.json(
    { error: { code, message, retryable: status >= 500 }, request_id: requestId },
    { status, headers: { "x-request-id": requestId, "cache-control": "no-store" } },
  );
}

class BodyTooLarge extends Error {}

async function readBody(request: Request): Promise<ArrayBuffer | undefined> {
  if (!request.body) return undefined;
  if (Number(request.headers.get("content-length")) > maxBodyBytes) throw new BodyTooLarge();

  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let length = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      length += value.byteLength;
      if (length > maxBodyBytes) {
        void reader.cancel().catch(() => {});
        throw new BodyTooLarge();
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }

  const body = new Uint8Array(length);
  let offset = 0;
  for (const chunk of chunks) {
    body.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return body.buffer;
}

function isInferencePath(path: string): boolean {
  return path === "/api/v1/voice/transcribe" || path === "/api/v1/teacher/intent" || path === "/api/v1/teacher/generated-drafts"
    || /^\/api\/v1\/sessions\/[^/]+\/rounds\/[^/]+\/intervention\/synthesis$/.test(path)
    || /^\/api\/v1\/sessions\/[^/]+\/rounds\/[^/]+\/reflection$/.test(path)
    || /^\/api\/v1\/sessions\/[^/]+\/rounds\/[^/]+\/assignments\/[^/]+\/answer$/.test(path);
}

function sameAuthority(request: Request, incoming: URL): boolean {
  try {
    const header = request.headers.get("origin");
    if (!header) return false;
    const origin = new URL(header);
    return origin.origin === header && origin.host === (request.headers.get("host") ?? incoming.host);
  } catch {
    return false;
  }
}

export async function proxyApi(request: Request): Promise<Response> {
  const incoming = new URL(request.url);
  if (!incoming.pathname.startsWith("/api/v1/")) {
    return proxyError(404, "NOT_FOUND", "This endpoint was not found.");
  }

  const inference = isInferencePath(incoming.pathname);
  if (inference && (request.headers.has("x-voice-invite") || request.headers.has("origin")) && !sameAuthority(request, incoming)) {
    return proxyError(403, "VOICE_ORIGIN_DENIED", "Voice requests must come from the classroom site.");
  }

  let body: ArrayBuffer | undefined;
  try {
    body = await readBody(request);
  } catch (error) {
    return error instanceof BodyTooLarge
      ? proxyError(413, "PAYLOAD_TOO_LARGE", "The request exceeds the 8 MiB limit.")
      : proxyError(400, "INVALID_INPUT", "The request body could not be read.");
  }

  try {
    const upstream = new URL(process.env.BACKEND_INTERNAL_URL ?? "http://backend:8000");
    upstream.pathname = incoming.pathname;
    upstream.search = incoming.search;

    const response = await fetch(upstream, {
      method: request.method,
      headers: selectHeaders(request.headers, inference ? [...requestHeaders, "origin", "x-voice-invite", "prefer"] : requestHeaders),
      body,
      cache: "no-store",
      redirect: "manual",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(30_000)]),
    });
    const headers = selectHeaders(response.headers, responseHeaders);
    headers.set("cache-control", "no-store");
    const release = process.env.DOUBTMAP_RELEASE_SHA;
    if (release && /^[0-9a-f]{40}$/.test(release)) headers.set("x-doubtmap-frontend-release", release);
    return new Response(response.body, { status: response.status, headers });
  } catch (error) {
    return error instanceof Error && error.name === "TimeoutError"
      ? proxyError(504, "BACKEND_TIMEOUT", "The backend took too long to respond.")
      : proxyError(503, "BACKEND_UNAVAILABLE", "The backend could not be reached.");
  }
}
