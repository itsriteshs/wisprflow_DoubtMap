import { chromium, expect, test } from "@playwright/test";

const origin = "http://localhost:3000";
const invite = process.env.DOUBTMAP_TEST_INVITE;
const fixtureTranscript = "Automated fixture: the congestion window grows.";

async function mediaFixture() {
  const browser = await chromium.launch({
    args: ["--use-fake-device-for-media-stream", "--use-file-for-fake-audio-capture=/tests/microphone.wav", "--use-fake-ui-for-media-stream"],
  });
  const context = await browser.newContext({ baseURL: origin, permissions: ["microphone"] });
  await context.addInitScript(() => {
    const nativeGet = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    const nativeStop = MediaStreamTrack.prototype.stop;
    window.voiceFixture = { tracks: [], stopped: 0, cancels: 0, speaks: 0, denyNext: false };
    navigator.mediaDevices.getUserMedia = async (options) => {
      if (window.voiceFixture.denyNext) {
        window.voiceFixture.denyNext = false;
        throw new DOMException("Permission denied by test", "NotAllowedError");
      }
      const stream = await nativeGet(options);
      window.voiceFixture.tracks.push(...stream.getTracks());
      return stream;
    };
    MediaStreamTrack.prototype.stop = function () {
      window.voiceFixture.stopped += 1;
      return nativeStop.apply(this, arguments);
    };
    const speech = new EventTarget();
    speech.getVoices = () => [{ lang: "en-IN", localService: true }, { lang: "ta-IN", localService: true }];
    speech.cancel = () => { window.voiceFixture.cancels += 1; };
    speech.speak = () => { window.voiceFixture.speaks += 1; };
    Object.defineProperty(window, "speechSynthesis", { value: speech });
    Object.defineProperty(window, "SpeechSynthesisUtterance", { value: class {
      constructor(text) { this.text = text; }
    } });
  });
  return { browser, context };
}

async function access(page) {
  await expect(page.getByLabel("Voice access code")).toBeVisible();
  await page.getByLabel("Voice access code").fill(invite);
}

async function recording(page) {
  try {
    await expect(page.getByText(/Recording ·/)).toBeVisible();
  } catch (error) {
    const messages = await page.locator("main [role=alert]").allTextContents();
    throw new Error(`Recording did not start. Visible errors: ${messages.join(" ")}`, { cause: error });
  }
  await expect.poll(() => page.evaluate(() => window.voiceFixture.tracks.some((track) => track.readyState === "live"))).toBe(true);
}

async function inactiveTracks(page) {
  await expect.poll(() => page.evaluate(() => {
    const tracks = window.voiceFixture.tracks;
    return tracks.length > 0 && tracks.every((track) => track.readyState === "ended");
  })).toBe(true);
}

test("fixture teacher recorder handles permission failure, cancel, 20s auto-stop and edited confirmation", async () => {
  const { browser, context } = await mediaFixture();
  try {
    const page = await context.newPage();
    await page.goto("/teacher/new");
    let localUploads = 0;
    const countUpload = (request) => {
      if (request.url().endsWith("/voice/transcribe")) localUploads += 1;
    };
    page.on("request", countUpload);
    await page.getByRole("button", { name: "Test microphone" }).click();
    await page.getByRole("button", { name: "Record microphone test" }).click();
    await recording(page);
    await expect(page.getByLabel("Microphone input level")).toBeVisible();
    await page.waitForTimeout(500);
    await page.getByRole("button", { name: "Stop test recording" }).click();
    await expect(page.getByLabel("Play your recording")).toHaveAttribute("src", /^blob:/);
    await page.getByRole("button", { name: "Close microphone test" }).click();
    await expect(page.getByLabel("Play your recording")).toHaveCount(0);
    expect(localUploads).toBe(0);
    page.off("request", countUpload);
    await access(page);
    await page.evaluate(() => { window.voiceFixture.denyNext = true; });
    await page.getByRole("button", { name: "Start microphone" }).click();
    await expect(page.getByRole("main").getByRole("alert")).toContainText("Microphone permission was denied");
    await page.getByRole("button", { name: "Record again" }).click();
    await recording(page);
    await page.getByRole("button", { name: "Cancel", exact: true }).click();
    await inactiveTracks(page);

    const response = page.waitForResponse((result) => result.url().endsWith("/api/v1/voice/transcribe"));
    await page.getByRole("button", { name: "Start microphone" }).click();
    await recording(page);
    await expect(page.getByText(/Recording · [0-9]+ \/ 20 seconds/)).toBeVisible();
    await expect(page.getByLabel("Review and edit transcript")).toHaveValue(fixtureTranscript, { timeout: 30_000 });
    expect((await response).status()).toBe(200);
    await inactiveTracks(page);
    await expect(page.getByRole("button", { name: "Confirm transcript" })).toBeDisabled();
    await expect(page.getByLabel("Play your recording")).toHaveAttribute("src", /^blob:/);
    await page.getByRole("checkbox", { name: "Use this transcript anyway" }).check();
    await expect(page.getByRole("button", { name: "Confirm transcript" })).toBeEnabled();
    if (process.env.DOUBTMAP_SCREENSHOTS) {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.locator(".voice-panel[data-phase=REVIEW]").screenshot({
        path: `${process.env.DOUBTMAP_SCREENSHOTS}/transcript-review-390.png`, animations: "disabled",
        mask: [page.getByLabel("Voice access code")], maskColor: "#E3EDF0",
      });
    }
    await page.getByLabel("Review and edit transcript").fill("Check slow start and congestion avoidance for two minutes.");
    await page.getByRole("button", { name: "Confirm transcript" }).click();
    await expect(page.getByRole("heading", { name: "Confirmed draft instruction" })).toBeVisible();
    await expect(page.getByLabel("Topic", { exact: true })).toHaveValue("tcp_congestion_control");
    await expect(page.getByRole("heading", { name: "Assessment preview" })).toBeVisible();
    await expect(page.getByLabel("Duration (seconds)")).toHaveValue("120");
    await page.getByRole("button", { name: "Replay" }).click();
    await expect.poll(() => page.evaluate(() => window.voiceFixture.speaks)).toBe(1);
  } finally {
    await browser.close();
  }
});

test("fixture student voice uses active session auth, stops replay, and discards audio at deadline", async () => {
  const { browser, context } = await mediaFixture();
  const teacherContext = await browser.newContext({ baseURL: origin });
  try {
    const teacher = await teacherContext.newPage();
    const student = await context.newPage();
    await teacher.goto("/teacher/new");
    await teacher.getByLabel("Topic", { exact: true }).selectOption({ label: "TCP congestion control" });
    await teacher.getByLabel("Slow start", { exact: true }).check();
    await teacher.getByLabel("Duration (seconds)").fill("30");
    await teacher.getByRole("button", { name: "Preview assessment" }).click();
    await teacher.getByRole("button", { name: "Confirm and create lobby" }).click();
    const link = await teacher.getByRole("link", { name: "Student joining URL" }).getAttribute("href");

    await student.goto(link);
    await student.getByLabel("Language preference").selectOption("tanglish");
    await student.getByRole("checkbox", { name: /I agree to join/ }).check();
    await student.getByRole("button", { name: "Join assessment" }).click();
    await expect(student.getByText("Waiting for your teacher to start the assessment.")).toBeVisible();
    await expect(student.getByRole("heading", { name: "Assessment question" })).toHaveCount(0);

    await teacher.getByRole("button", { name: "Start assessment" }).click();
    await expect(student.getByRole("heading", { name: "Assessment question" })).toBeVisible();
    await access(student);
    await student.getByRole("button", { name: "Replay" }).click();
    await expect.poll(() => student.evaluate(() => window.voiceFixture.speaks)).toBe(1);
    const before = await student.evaluate(() => window.voiceFixture.cancels);
    await student.getByRole("button", { name: "Start microphone" }).click();
    await recording(student);
    await expect(student.getByRole("button", { name: "Stop playback" })).toBeDisabled();
    expect(await student.evaluate(() => window.voiceFixture.cancels)).toBeGreaterThan(before);
    await student.waitForTimeout(1_450);
    const response = student.waitForResponse((result) => result.url().endsWith("/api/v1/voice/transcribe"));
    await student.getByRole("button", { name: "Stop recording" }).click();
    expect((await response).status()).toBe(200);
    await expect(student.getByLabel("Review and edit transcript")).toHaveValue(fixtureTranscript);
    await student.getByLabel("Review and edit transcript").fill("cwnd doubles approximately per RTT.");
    await student.getByRole("button", { name: "Confirm transcript" }).click();
    await expect(student.getByRole("heading", { name: "Follow-up question" })).toBeVisible();
    await inactiveTracks(student);
    await expect(student.getByRole("timer")).toHaveText(/0:0[3-5]/, { timeout: 35_000 });

    let lateUploads = 0;
    student.on("request", (request) => {
      if (request.url().endsWith("/api/v1/voice/transcribe")) lateUploads += 1;
    });
    await student.getByRole("button", { name: "Start microphone" }).click();
    await recording(student);
    await expect(student.getByText("The assessment has ended.")).toBeVisible();
    await inactiveTracks(student);
    expect(lateUploads).toBe(0);
    await expect(student.getByRole("heading", { name: "Follow-up question" })).toHaveCount(0);
  } finally {
    await browser.close();
  }
});
