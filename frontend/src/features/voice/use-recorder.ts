"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/api/client";
import { transcribeAudio, type VoiceResponse, type VoiceScope } from "@/lib/api/voice";
import { captureLimit, extensionForMime, MAX_AUDIO_BYTES, micError, preferredMime } from "./media";
import { stopSpeech } from "./speech";

const MAX_ATTEMPTS = 3;
const DEADLINE_MESSAGE = "The assessment time has ended.";

export type CaptureState =
  | { phase: "IDLE" | "REQUESTING_PERMISSION" | "PROCESSING" | "CONFIRMED" }
  | { phase: "RECORDING"; elapsed: number; level: number }
  | { phase: "REVIEW"; result: VoiceResponse; clip: Clip }
  | { phase: "LOCAL_REVIEW"; clip: Clip }
  | { phase: "ERROR"; message: string; retryAfter?: number; clip?: Clip };

type Clip = { audio: Blob; duration: number; extension: string };

type Capture = {
  abort: AbortController;
  stream?: MediaStream;
  recorder?: MediaRecorder;
  chunks: Blob[];
  bytes: number;
  started: number;
  meter?: AudioContext;
  timer?: ReturnType<typeof setTimeout>;
  tick?: ReturnType<typeof setInterval>;
};

let captureOwner: Capture | null = null;
let selectedInput = "";

function stopTracks(capture: Capture) {
  if (capture.meter) void capture.meter.close().catch(() => {});
  capture.meter = undefined;
  for (const track of capture.stream?.getTracks() ?? []) {
    track.onended = null;
    track.stop();
  }
  capture.stream = undefined;
  if (captureOwner === capture) captureOwner = null;
}

function dispose(capture: Capture) {
  capture.abort.abort();
  clearTimeout(capture.timer);
  clearInterval(capture.tick);
  if (capture.recorder) {
    capture.recorder.ondataavailable = null;
    capture.recorder.onstop = null;
    capture.recorder.onerror = null;
    if (capture.recorder.state !== "inactive") {
      try { capture.recorder.stop(); } catch { /* Track cleanup still runs. */ }
    }
  }
  stopTracks(capture);
  capture.chunks = [];
}

type Options = {
  scope: VoiceScope;
  invite: string;
  deadline?: number;
  disabled: boolean;
  localOnly?: boolean;
  onError?: (message: string) => void;
  onCancel?: () => void;
};

export function useRecorder(options: Options) {
  const [state, setState] = useState<CaptureState>({ phase: "IDLE" });
  const [attempts, setAttempts] = useState(0);
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [device, setCurrentDevice] = useState("");
  const operation = useRef<Capture | null>(null);
  const optionsRef = useRef(options);
  useEffect(() => { optionsRef.current = options; }, [options]);

  const retire = useCallback(() => {
    const active = operation.current;
    operation.current = null;
    if (active) dispose(active);
  }, []);

  const fail = useCallback((message: string, retryAfter?: number) => {
    retire();
    setState({ phase: "ERROR", message, retryAfter });
    optionsRef.current.onError?.(message);
  }, [retire]);

  const cancel = useCallback(() => {
    retire();
    setState({ phase: "IDLE" });
    optionsRef.current.onCancel?.();
  }, [retire]);

  const remaining = useCallback(() => (optionsRef.current.deadline ?? Number.POSITIVE_INFINITY) - performance.now(), []);
  const refreshDevices = useCallback(async () => {
    const inputs = (await navigator.mediaDevices?.enumerateDevices().catch(() => []) ?? [])
      .filter((item) => item.kind === "audioinput" && item.deviceId && item.label);
    setDevices(inputs);
    if (!inputs.some((item) => item.deviceId === selectedInput)) selectedInput = "";
    setCurrentDevice(selectedInput);
  }, []);

  function setDevice(id: string) {
    selectedInput = id;
    setCurrentDevice(id);
  }

  function stop() {
    const capture = operation.current;
    if (!capture?.recorder || capture.recorder.state !== "recording") return;
    if (remaining() <= 0) {
      fail(DEADLINE_MESSAGE);
      return;
    }
    clearInterval(capture.tick);
    clearTimeout(capture.timer);
    setState({ phase: "PROCESSING" });
    try {
      capture.recorder.stop();
      // The final dataavailable event may arrive after stop(). Bound the wait.
      capture.timer = setTimeout(() => fail("The recorder could not finish. Record again or use text."), 1_500);
    } catch {
      fail("The recorder could not stop. Record again or use text.");
    }
  }

  async function finish(capture: Capture) {
    if (operation.current !== capture || !capture.recorder) return;
    clearTimeout(capture.timer);
    clearInterval(capture.tick);
    stopTracks(capture);
    if (remaining() <= 0) {
      fail(DEADLINE_MESSAGE);
      return;
    }
    const mime = capture.chunks.find((part) => part.type)?.type || capture.recorder.mimeType;
    const extension = extensionForMime(mime);
    if (!capture.bytes || !extension) {
      fail("No supported audio was recorded. Record again or use text.");
      return;
    }
    const clip = { audio: new Blob(capture.chunks, { type: mime }),
      duration: (performance.now() - capture.started) / 1_000, extension };
    capture.chunks = [];
    if (optionsRef.current.localOnly) {
      retire();
      setState({ phase: "LOCAL_REVIEW", clip });
      return;
    }
    await transcribe(capture, clip);
  }

  async function transcribe(capture: Capture, clip: Clip) {
    setState({ phase: "PROCESSING" });
    const { scope, invite } = optionsRef.current;
    try {
      const result = await transcribeAudio(clip.audio, clip.extension, scope, invite, capture.abort.signal);
      if (operation.current !== capture) return;
      if (remaining() <= 0) {
        fail(DEADLINE_MESSAGE);
        return;
      }
      retire();
      setState({ phase: "REVIEW", result, clip });
    } catch (error) {
      if (operation.current !== capture) return;
      const message = error instanceof ApiError ? error.message
        : error instanceof Error && error.name === "TimeoutError" ? "The voice request timed out. Try again or use text."
        : "Could not reach transcription. Check your connection or use text.";
      const recoverable = !(error instanceof ApiError) || error.status >= 429;
      retire();
      setState({ phase: "ERROR", message, retryAfter: error instanceof ApiError ? error.retryAfter : undefined,
        clip: recoverable ? clip : undefined });
      optionsRef.current.onError?.(message);
    }
  }

  function retryTranscription() {
    if (state.phase !== "ERROR" || !state.clip || operation.current || optionsRef.current.disabled) return;
    const capture: Capture = { abort: new AbortController(), chunks: [], bytes: 0, started: 0 };
    operation.current = capture;
    void transcribe(capture, state.clip);
  }

  async function start() {
    const { disabled } = optionsRef.current;
    if (operation.current || disabled || (!optionsRef.current.localOnly && attempts >= MAX_ATTEMPTS)) return;
    if (remaining() <= 0) return fail(DEADLINE_MESSAGE);
    if (!window.isSecureContext) return fail("Microphone recording requires HTTPS or localhost. Use text on this page.");
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      return fail("This browser does not support microphone recording. Use text instead.");
    }
    if (captureOwner) return fail("Another recording is already in progress.");

    const capture: Capture = { abort: new AbortController(), chunks: [], bytes: 0, started: 0 };
    operation.current = capture;
    captureOwner = capture;
    stopSpeech();
    setState({ phase: "REQUESTING_PERMISSION" });
    try {
      const audio = { echoCancellation: true, noiseSuppression: true, autoGainControl: true };
      const input = selectedInput || device;
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: input ? { ...audio, deviceId: { exact: input } } : audio, video: false,
      }).catch((error: unknown) => {
        if (!input || !(error instanceof DOMException)
          || !["OverconstrainedError", "NotFoundError"].includes(error.name)) throw error;
        setDevice("");
        return navigator.mediaDevices.getUserMedia({ audio, video: false });
      });
      capture.stream = stream;
      if (operation.current !== capture) {
        stopTracks(capture);
        return;
      }
      if (document.hidden) return fail("Return to this tab before recording, or use text.");
      if (remaining() <= 0) return fail(DEADLINE_MESSAGE);
      void refreshDevices();
      let measure = () => 0;
      try {
        const audioContext = new AudioContext();
        capture.meter = audioContext;
        const analyser = audioContext.createAnalyser();
        audioContext.createMediaStreamSource(stream).connect(analyser);
        const samples = new Uint8Array(analyser.fftSize);
        void audioContext.resume().catch(() => {});
        measure = () => {
          analyser.getByteTimeDomainData(samples);
          return Math.min(1, Math.sqrt(samples.reduce((sum, sample) => sum + (sample - 128) ** 2, 0) / samples.length) / 32);
        };
      } catch { /* Recording still works on browsers without Web Audio. */ }
      const mimeType = typeof MediaRecorder.isTypeSupported === "function"
        ? preferredMime((mime) => MediaRecorder.isTypeSupported(mime)) : undefined;
      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      capture.recorder = recorder;
      recorder.ondataavailable = ({ data }) => {
        if (operation.current !== capture || !data.size) return;
        capture.bytes += data.size;
        if (capture.bytes > MAX_AUDIO_BYTES) {
          fail("The recording is larger than 5 MiB. Record a shorter clip or use text.");
          return;
        }
        capture.chunks.push(data);
      };
      recorder.onstop = () => { void finish(capture); };
      recorder.onerror = () => fail("The microphone recording failed. Check the device or use text.");
      for (const track of stream.getTracks()) {
        track.onended = () => fail("The microphone disconnected. Reconnect it or use text.");
      }
      recorder.start(250);
      setAttempts((count) => count + 1);
      capture.started = performance.now();
      setState({ phase: "RECORDING", elapsed: 0, level: 0 });
      capture.tick = setInterval(() => {
        if (operation.current === capture && recorder.state === "recording") {
          setState({ phase: "RECORDING", elapsed: Math.min(20, Math.floor((performance.now() - capture.started) / 1000)),
            level: measure() });
        }
      }, 200);
      // Round expiry is handled by the deadline effect, which tracks the latest poll.
      const end = captureLimit(capture.started);
      capture.timer = setTimeout(stop, Math.max(0, end - performance.now()));
    } catch (error) {
      if (operation.current === capture) fail(micError(error));
    }
  }

  useEffect(() => () => retire(), [retire]);
  useEffect(() => {
    const media = navigator.mediaDevices;
    const hidden = () => {
      if (document.hidden && operation.current && captureOwner === operation.current) {
        fail("Recording stopped when the page went into the background. Record again or use text.");
      }
    };
    document.addEventListener("visibilitychange", hidden);
    media?.addEventListener?.("devicechange", refreshDevices);
    return () => {
      document.removeEventListener("visibilitychange", hidden);
      media?.removeEventListener?.("devicechange", refreshDevices);
    };
  }, [fail, refreshDevices]);

  useEffect(() => {
    if (options.deadline === undefined) return;
    const timer = setTimeout(() => {
      retire();
      setState((current) => ["IDLE", "CONFIRMED"].includes(current.phase) ? current : { phase: "ERROR", message: DEADLINE_MESSAGE });
    }, Math.max(0, options.deadline - performance.now()));
    return () => clearTimeout(timer);
  }, [retire, options.deadline]);

  useEffect(() => {
    if (!options.disabled) return;
    const timer = setTimeout(() => {
      if (operation.current) cancel();
    }, 0);
    return () => clearTimeout(timer);
  }, [options.disabled, cancel]);

  return {
    state, start, stop, cancel, devices, device, setDevice, retryTranscription,
    canRecordAgain: options.localOnly || attempts < MAX_ATTEMPTS,
    markConfirmed: () => {
      if (options.scope.purpose === "TEACHER_DRAFT") setAttempts(0);
      setState({ phase: "CONFIRMED" });
    },
    remaining,
  };
}
