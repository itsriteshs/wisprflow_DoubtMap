export const MAX_RECORDING_MS = 20_000;
export const MAX_AUDIO_BYTES = 5 * 1024 * 1024;

const FORMATS = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4;codecs=mp4a.40.2", "audio/mp4", "audio/wav"];

export function preferredMime(supports: (value: string) => boolean): string | undefined {
  return FORMATS.find(supports);
}

export function extensionForMime(mime: string): string | undefined {
  switch (mime.split(";", 1)[0].trim().toLowerCase()) {
    case "audio/webm":
    case "video/webm":
      return "webm";
    case "audio/mp4":
    case "video/mp4":
    case "audio/x-m4a":
      return "m4a";
    case "audio/wav":
    case "audio/x-wav":
    case "audio/wave":
      return "wav";
    default:
      return undefined;
  }
}

export function captureLimit(start: number, deadline?: number): number {
  return Math.min(start + MAX_RECORDING_MS, deadline ?? Number.POSITIVE_INFINITY);
}

export function micError(error: unknown): string {
  if (!(error instanceof Error)) return "Microphone access failed. Check your input or use text.";
  switch (error.name) {
    case "NotAllowedError":
    case "PermissionDeniedError":
      return "Microphone permission was denied. Allow it for this site in the browser. If it is still blocked, check your device’s microphone privacy settings or use text.";
    case "NotFoundError":
    case "DevicesNotFoundError":
      return "No microphone was found. Connect a microphone or use text.";
    case "NotSupportedError":
      return "This browser could not start a supported audio recording. Use text or try another browser.";
    case "NotReadableError":
    case "AbortError":
      return "The microphone could not be opened. Check whether another app is using it or use text.";
    default:
      return error.message;
  }
}
