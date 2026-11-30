import { chromium, expect, test } from "@playwright/test";

const invite = process.env.DOUBTMAP_TEST_INVITE;
const origin = "http://localhost:3000";

async function command(page, text) {
  if (invite) {
    await page.getByLabel("Voice access code").fill(invite);
    await page.getByRole("button", { name: "Start microphone" }).click();
    await expect(page.getByText(/Recording ·/)).toBeVisible();
    await page.waitForTimeout(500);
    await page.getByRole("button", { name: "Stop recording" }).click();
    await page.getByLabel("Review and edit transcript").fill(text);
    await page.getByRole("button", { name: "Confirm transcript" }).click();
  } else {
    await page.getByRole("button", { name: "Use text instead" }).click();
    await page.getByLabel("Transcript text").fill(text);
    await page.getByRole("button", { name: "Confirm text" }).click();
  }
}

test(`teacher commands create a lobby and start an independently joined student with ${invite ? "fixture voice" : "keyless text"}`, async () => {
  const browser = await chromium.launch({ args: invite
    ? ["--use-fake-device-for-media-stream", "--use-file-for-fake-audio-capture=/tests/microphone.wav", "--use-fake-ui-for-media-stream"] : [] });
  const teacherContext = await browser.newContext({ baseURL: origin, permissions: invite ? ["microphone"] : [] });
  const studentContext = await browser.newContext({ baseURL: origin });
  try {
    const teacher = await teacherContext.newPage();
    const student = await studentContext.newPage();
    let creations = 0;
    teacher.on("request", (request) => {
      if (request.url().endsWith("/api/v1/sessions") && request.method() === "POST") creations += 1;
    });
    await teacher.goto("/teacher/new");
    await command(teacher, "Check slow start and congestion avoidance for two minutes for 23 students.");
    await expect(teacher.getByLabel("Topic", { exact: true })).toHaveValue("tcp_congestion_control");
    await expect(teacher.getByLabel("Slow start", { exact: true })).toBeChecked();
    await expect(teacher.getByLabel("Congestion avoidance", { exact: true })).toBeChecked();
    await expect(teacher.getByLabel("Duration (seconds)")).toHaveValue("120");
    await expect(teacher.getByLabel(/Expected classroom size/)).toHaveValue("23");
    await expect(teacher.getByText("Congestion window (prerequisite)", { exact: true })).toBeVisible();
    await expect(teacher.getByRole("heading", { name: "Assessment questions" })).toBeVisible();
    await command(teacher, "Make it three minutes.");
    await expect(teacher.getByLabel("Duration (seconds)")).toHaveValue("180");
    await expect(teacher.getByLabel("Topic", { exact: true })).toHaveValue("tcp_congestion_control");
    await expect(teacher.getByLabel("Slow start", { exact: true })).toBeChecked();
    await expect(teacher.getByLabel("Congestion avoidance", { exact: true })).toBeChecked();
    await command(teacher, "Yes, start.");
    await expect(teacher.getByText("Confirm to create the classroom lobby. The timer will stay stopped.")).toBeVisible();
    expect(creations).toBe(0);
    await teacher.getByRole("button", { name: "Confirm and create lobby" }).evaluate((button) => {
      button.click();
      button.click();
    });
    await expect(teacher.getByText("Lobby open", { exact: true })).toBeVisible();
    expect(creations).toBe(1);
    await expect(teacher.getByText("Expected classroom size 23")).toBeVisible();
    await teacher.reload();
    await expect(teacher.getByText("Expected classroom size 23")).toBeVisible();
    await expect(teacher.getByRole("img", { name: "Student joining QR code" })).toBeVisible();
    const link = await teacher.getByRole("link", { name: "Student joining URL" }).getAttribute("href");
    await student.goto(link);
    await student.getByLabel("Language preference").selectOption("en");
    await student.getByRole("checkbox", { name: /I agree to join/ }).check();
    await student.getByRole("button", { name: "Join assessment" }).click();
    await expect(student.getByText("Waiting for your teacher to start the assessment.")).toBeVisible();
    await expect(teacher.getByTestId("participant-count")).toHaveText("Participants joined 1");

    await command(teacher, "Begin the assessment.");
    const start = teacher.getByRole("button", { name: "Confirm and start timer" });
    await expect(start).toBeEnabled();
    await expect(student.getByRole("timer")).toHaveCount(0);
    await start.click();
    for (const page of [teacher, student]) {
      await expect(page.getByText(/^Assessment in progress\.?$/)).toBeVisible();
      await expect(page.getByRole("timer")).toHaveText(/^(3:00|2:5[5-9])$/);
    }
    await teacher.getByRole("button", { name: "Delete session" }).click();
    await teacher.getByRole("button", { name: "Confirm deletion" }).click();
    await expect(teacher.getByRole("heading", { name: "Session deleted" })).toBeVisible();
  } finally {
    await browser.close();
  }
});
