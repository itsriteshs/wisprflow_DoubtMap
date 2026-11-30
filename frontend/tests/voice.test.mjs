import assert from "node:assert/strict";
import { test } from "node:test";
import { captureLimit, extensionForMime, micError, preferredMime } from "../src/features/voice/media.ts";
import { selectVoice } from "../src/features/voice/speech.ts";

test("recording selects a supported MIME and names files from actual recorder metadata", () => {
  assert.equal(preferredMime((type) => type === "audio/mp4"), "audio/mp4");
  assert.equal(preferredMime((type) => type === "audio/webm;codecs=opus"), "audio/webm;codecs=opus");
  assert.equal(preferredMime(() => false), undefined);
  assert.equal(extensionForMime("audio/mp4;codecs=mp4a.40.2"), "m4a");
  assert.equal(extensionForMime("audio/webm;codecs=opus"), "webm");
  assert.equal(extensionForMime("audio/wav"), "wav");
  assert.equal(extensionForMime("text/html"), undefined);
});

test("clip time is bounded by 20 seconds and the server-calibrated deadline", () => {
  assert.equal(captureLimit(10), 20_010);
  assert.equal(captureLimit(10, 17_000), 17_000);
  assert.equal(captureLimit(10, 60_000), 20_010);
  assert.match(micError(new DOMException("", "NotAllowedError")), /permission was denied/);
  assert.match(micError(new DOMException("", "NotFoundError")), /No microphone/);
  assert.match(micError(new DOMException("", "NotReadableError")), /could not be opened/);
});

test("browser voices use real locale matches and the documented mixed-language fallback", () => {
  const voices = [{ lang: "en-US" }, { lang: "en-IN" }, { lang: "hi-IN" }, { lang: "ta-SG" }];
  assert.equal(selectVoice(voices, "en").lang, "en-IN");
  assert.equal(selectVoice(voices, "hinglish").lang, "hi-IN");
  assert.equal(selectVoice(voices, "tanglish").lang, "ta-SG");
  assert.equal(selectVoice(voices.slice(0, 2), "tanglish").lang, "en-IN");
  assert.equal(selectVoice(voices.slice(0, 2), "ta"), undefined);
});
