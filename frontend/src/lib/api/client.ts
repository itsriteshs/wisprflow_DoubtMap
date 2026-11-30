// Checked against /api/v1 response contracts before use in the UI.
type ProviderState = "AVAILABLE" | "KEY_NOT_SET" | "DISABLED" | "UNAVAILABLE";
type Mode = "FULL" | "KEYLESS" | "DEGRADED";

export type Health = { status: "ok" | "unavailable"; db: "ok" | "unavailable" };
export type Capabilities = {
  mode: Mode;
  stt: ProviderState;
  reasoner: ProviderState;
  tts: "CLIENT_DEPENDENT";
  stt_verified?: boolean;
  stt_last_success_at?: string;
  reasoning_last_success_at?: string;
  topic_generation?: "GROQ" | "GEMINI" | "UNAVAILABLE";
  gemini_synthesis?: true;
  gemini_diagnostics?: true;
  analysis_error?: string;
  voice_access?: "PUBLIC" | "INVITE_REQUIRED" | "GUARD_NOT_CONFIGURED";
  limits: {
    max_concurrent: number;
    max_requests_per_minute: number;
    max_requests_per_day: number;
    timeout_seconds: number;
  };
};
export type TopicSummary = {
  id: string;
  title: string;
  description: string;
  version: number;
  concepts: { id: string; label: string }[];
};

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly requestId: string | null,
    readonly code: string = "UNEXPECTED_RESPONSE",
    readonly retryAfter?: number,
  ) {
    super(message);
  }
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function isPositiveInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isInteger(value) && value > 0;
}

function isHealth(value: unknown): value is Health {
  return isRecord(value)
    && (value.status === "ok" || value.status === "unavailable")
    && value.db === value.status;
}

function isProviderState(value: unknown): value is ProviderState {
  return ["AVAILABLE", "KEY_NOT_SET", "DISABLED", "UNAVAILABLE"].some((state) => state === value);
}

function isCapabilities(value: unknown): value is Capabilities {
  return isRecord(value)
    && ["FULL", "KEYLESS", "DEGRADED"].some((mode) => mode === value.mode)
    && isProviderState(value.stt)
    && isProviderState(value.reasoner)
    && value.tts === "CLIENT_DEPENDENT"
    && (value.stt_verified === undefined || typeof value.stt_verified === "boolean")
    && (value.stt_last_success_at === undefined || typeof value.stt_last_success_at === "string")
    && (value.reasoning_last_success_at === undefined || typeof value.reasoning_last_success_at === "string")
    && (value.topic_generation === undefined || ["GROQ", "GEMINI", "UNAVAILABLE"].some((mode) => mode === value.topic_generation))
    && (value.gemini_synthesis === undefined || value.gemini_synthesis === true)
    && (value.gemini_diagnostics === undefined || value.gemini_diagnostics === true)
    && (value.analysis_error === undefined || typeof value.analysis_error === "string")
    && (value.voice_access === undefined || value.voice_access === "PUBLIC" || value.voice_access === "INVITE_REQUIRED" || value.voice_access === "GUARD_NOT_CONFIGURED")
    && isRecord(value.limits)
    && isPositiveInteger(value.limits.max_concurrent)
    && isPositiveInteger(value.limits.max_requests_per_minute)
    && isPositiveInteger(value.limits.max_requests_per_day)
    && isPositiveInteger(value.limits.timeout_seconds);
}

export function isTopics(value: unknown): value is TopicSummary[] {
  return Array.isArray(value) && value.every((topic: unknown) =>
    isRecord(topic)
    && typeof topic.id === "string"
    && typeof topic.title === "string"
    && typeof topic.description === "string"
    && isPositiveInteger(topic.version)
    && Array.isArray(topic.concepts)
    && topic.concepts.every((concept: unknown) =>
      isRecord(concept) && typeof concept.id === "string" && typeof concept.label === "string"
    )
  );
}

export async function requestApi<T>(
  path: string,
  isExpected: (value: unknown) => value is T,
  options: RequestInit = {},
  acceptUnavailable = false,
): Promise<T> {
  const response = await fetch(`/api/v1/${path}`, { ...options, signal: options.signal ?? AbortSignal.timeout(12_000), cache: "no-store" });
  const data: unknown = response.status === 204 ? undefined : await response.json().catch(() => null);
  const requestId = response.headers.get("x-request-id");
  if (isExpected(data) && (response.ok || (acceptUnavailable && response.status === 503))) {
    return data;
  }
  if (isRecord(data) && isRecord(data.error) && typeof data.error.message === "string") {
    const retry = response.headers.get("retry-after");
    const retryAfter = retry && /^\d{1,9}$/.test(retry) ? Number(retry) : undefined;
    throw new ApiError(data.error.message, response.status, requestId,
      typeof data.error.code === "string" ? data.error.code : undefined, retryAfter);;
  }
  throw new ApiError("The API returned an unexpected response.", response.status, requestId);
}

export const api = {
  health: (signal: AbortSignal) => requestApi("health", isHealth, { signal }, true),
  capabilities: (signal: AbortSignal) => requestApi("capabilities", isCapabilities, { signal }),
  topics: (signal: AbortSignal) => requestApi("topics", isTopics, { signal }),
};
