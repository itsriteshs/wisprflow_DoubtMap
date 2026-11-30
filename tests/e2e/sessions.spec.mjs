import { access, writeFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import jsQR from "jsqr";

const origin = "http://localhost:3000";
const endpoint = (code, path = "") => `${origin}/api/v1/sessions/${code}${path}`;

async function createLobby(teacher) {
  await teacher.goto(origin);
  await teacher.getByRole("link", { name: "Create a session" }).click();
  await teacher.getByLabel("Topic", { exact: true }).selectOption({ label: "TCP congestion control" });
  await teacher.getByLabel("Congestion avoidance", { exact: true }).check();
  await teacher.getByLabel("Duration (seconds)").fill("29");
  await teacher.getByRole("button", { name: "Preview assessment" }).click();
  await expect(teacher.getByRole("heading", { name: "Assessment preview" })).toHaveCount(0);
  await teacher.getByLabel("Duration (seconds)").fill("120");
  await teacher.getByLabel("Expected classroom size (optional)").fill("2");
  await teacher.getByRole("button", { name: "Preview assessment" }).click();
  await expect(teacher.getByRole("heading", { name: "Assessment preview" })).toBeVisible();
  await expect(teacher.getByText("Congestion window (prerequisite)", { exact: true })).toBeVisible();
  await expect(teacher.getByText("Slow-start threshold → Congestion avoidance", { exact: true })).toBeVisible();
  await teacher.getByRole("button", { name: "Confirm and create lobby" }).click();
  await expect(teacher.getByText("Lobby open", { exact: true })).toBeVisible();
  const code = await teacher.getByTestId("session-code").innerText();
  expect(code).toMatch(/^[A-Z0-9]{8}$/);
  return code;
}

async function join(student, language) {
  await student.getByLabel("Language preference").selectOption({ label: language });
  await student.getByRole("checkbox", { name: /I agree to join/ }).check();
  await student.getByRole("button", { name: "Join assessment" }).click();
  await expect(student.getByText("Waiting for your teacher to start the assessment.")).toBeVisible();
  await expect(student.getByText(`Language preference ${language}`)).toBeVisible();
}

async function credential(page, role, code) {
  const value = await page.evaluate(({ role, code }) => {
    const storage = role === "teacher" ? sessionStorage : localStorage;
    return storage.getItem(`doubtmap.v1.${role}.${code}`);
  }, { role, code });
  if (!value) throw new Error(`Expected a browser-stored ${role} credential.`);
  return { Authorization: `Bearer ${value}` };
}

async function roundState(context, code, role, headers) {
  const response = await context.request.get(endpoint(code, `/${role}/state`), { headers });
  expect(response.status()).toBe(200);
  return response.json();
}

async function timerSeconds(page) {
  const text = await page.getByRole("timer").innerText();
  const [minutes, seconds] = text.split(":").map(Number);
  return minutes * 60 + seconds;
}

test("teacher and two isolated students share a persistent, synchronized assessment", async ({ browser }) => {
  const teacherContext = await browser.newContext({ permissions: ["clipboard-read", "clipboard-write"] });
  const firstContext = await browser.newContext();
  const secondContext = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  try {
    const [teacher, first, second] = await Promise.all([teacherContext.newPage(), firstContext.newPage(), secondContext.newPage()]);
    const pageErrors = [];
    for (const page of [teacher, first, second]) page.on("pageerror", (error) => pageErrors.push(error.message));

    const code = await createLobby(teacher);
    const link = `${origin}/student/${code}`;
    await expect(teacher.getByRole("link", { name: "Student joining URL" })).toHaveAttribute("href", link);
    expect(new URL(teacher.url()).pathname).toBe(`/teacher/${code}`);
    await expect(teacher.getByTestId("participant-count")).toHaveText("Participants joined 0");
    await expect(teacher.getByText("Expected classroom size 2")).toBeVisible();
    await expect(teacher.getByText("Assessment duration 120 seconds")).toBeVisible();
    await teacher.getByRole("button", { name: "Copy link" }).click();
    await expect(teacher.getByText("Joining link copied.")).toBeVisible();
    expect(await teacher.evaluate(() => navigator.clipboard.readText())).toBe(link);

    await expect.poll(async () => {
      const image = await teacher.getByRole("img", { name: "Student joining QR code" }).evaluate((canvas) => {
        const { width, height } = canvas;
        return { width, height, pixels: Array.from(canvas.getContext("2d").getImageData(0, 0, width, height).data) };
      });
      return jsQR(new Uint8ClampedArray(image.pixels), image.width, image.height)?.data;
    }).toBe(link);

    await first.goto(link);
    await first.getByRole("button", { name: "Join assessment" }).click();
    await expect(first.getByRole("checkbox", { name: /I agree to join/ })).not.toBeChecked();
    await expect(teacher.getByTestId("participant-count")).toHaveText("Participants joined 0");
    await join(first, "Hindi");
    const firstHeaders = await credential(first, "student", code);
    const originalParticipant = await roundState(firstContext, code, "student", firstHeaders);
    await expect(teacher.getByTestId("participant-count")).toHaveText("Participants joined 1");
    await first.reload();
    await expect(first.getByText("Waiting for your teacher to start the assessment.")).toBeVisible();
    expect((await roundState(firstContext, code, "student", firstHeaders)).participant_id).toBe(originalParticipant.participant_id);
    await expect(teacher.getByTestId("participant-count")).toHaveText("Participants joined 1");

    await second.goto(origin);
    await second.getByRole("link", { name: "Join a session" }).click();
    await second.getByLabel("Session code").fill("bad");
    await second.getByRole("button", { name: "Continue" }).click();
    await expect(second.getByRole("main").getByRole("alert")).toContainText("eight-character session code");
    await second.getByLabel("Session code").fill(code.toLowerCase());
    await second.getByRole("button", { name: "Continue" }).click();
    await join(second, "Tanglish");
    const secondHeaders = await credential(second, "student", code);
    const otherParticipant = await roundState(secondContext, code, "student", secondHeaders);
    expect(otherParticipant.participant_id).not.toBe(originalParticipant.participant_id);
    await expect(teacher.getByTestId("participant-count")).toHaveText("Participants joined 2");
    expect(await second.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);

    const teacherHeaders = await credential(teacher, "teacher", code);
    const lobby = await roundState(teacherContext, code, "teacher", teacherHeaders);
    const round = lobby.round_state.round_id;
    expect(lobby.round_state.deadline_at).toBeNull();
    expect((await firstContext.request.get(endpoint(code, "/teacher/state"), { headers: firstHeaders })).status()).toBe(403);
    expect((await firstContext.request.post(endpoint(code, `/rounds/${round}/start`), { headers: firstHeaders, data: {} })).status()).toBe(403);
    expect((await firstContext.request.delete(endpoint(code), { headers: firstHeaders })).status()).toBe(403);

    await teacher.getByRole("button", { name: "Start assessment" }).click();
    for (const student of [first, second]) {
      await expect(student.getByText("Assessment in progress.", { exact: true })).toBeVisible();
      await expect(student.getByRole("heading", { name: "Assessment question" })).toBeVisible();
    }
    const active = await roundState(teacherContext, code, "teacher", teacherHeaders);
    const deadline = active.round_state.deadline_at;
    expect(Date.parse(deadline) - Date.parse(active.round_state.started_at)).toBe(120_000);
    await expect.poll(async () => Math.abs(await timerSeconds(first) - await timerSeconds(second))).toBeLessThanOrEqual(2);
    await expect.poll(() => timerSeconds(first)).toBeLessThan(117);
    const questionAtStart = await firstContext.request.post(endpoint(code, `/rounds/${round}/next`), { headers: firstHeaders, data: {} });
    const originalAssignment = (await questionAtStart.json()).assignment.assignment_id;
    const beforeReload = await timerSeconds(first);
    await first.reload();
    await expect(first.getByRole("timer")).toBeVisible();
    expect(await timerSeconds(first)).toBeLessThanOrEqual(beforeReload);
    expect((await roundState(firstContext, code, "student", firstHeaders)).round_state.deadline_at).toBe(deadline);

    await writeFile("/control/restart-requested", "");
    await expect.poll(async () => access("/control/restart-complete").then(() => true, () => false),
      { timeout: 45_000, message: "Wait for the isolated backend to restart." }).toBe(true);
    const recovered = await roundState(teacherContext, code, "teacher", teacherHeaders);
    expect(recovered.round_state).toMatchObject({ status: "ACTIVE", joined_count: 2, deadline_at: deadline, round_id: round });
    const restored = await roundState(firstContext, code, "student", firstHeaders);
    expect(restored.participant_id).toBe(originalParticipant.participant_id);
    expect(restored.round_state.deadline_at).toBe(deadline);
    const restoredAssignment = await firstContext.request.post(endpoint(code, `/rounds/${round}/next`), { headers: firstHeaders, data: {} });
    expect(restoredAssignment.status()).toBe(200);
    expect((await restoredAssignment.json()).assignment.assignment_id).toBe(originalAssignment);
    await expect(first.getByText("Assessment in progress.", { exact: true })).toBeVisible();

    expect((await secondContext.request.post(endpoint(code, `/rounds/${round}/end`), { headers: secondHeaders, data: {} })).status()).toBe(403);
    await teacher.getByRole("button", { name: "End assessment" }).click();
    await expect(teacher.getByText("Assessment complete", { exact: true })).toBeVisible();
    for (const student of [first, second]) await expect(student.getByText("The assessment has ended.")).toBeVisible();
    await expect(teacher.getByRole("button", { name: "Start assessment" })).toHaveCount(0);
    expect((await teacherContext.request.post(endpoint(code, `/rounds/${round}/start`), { headers: teacherHeaders, data: {} })).status()).toBe(409);
    expect(pageErrors).toEqual([]);
  } finally {
    await Promise.all([teacherContext.close(), firstContext.close(), secondContext.close()]);
  }
});

test("join errors and deleted rooms provide a way to recover", async ({ browser }) => {
  const teacherContext = await browser.newContext();
  const studentContext = await browser.newContext();
  try {
    const teacher = await teacherContext.newPage();
    const student = await studentContext.newPage();
    await student.goto(`${origin}/student/ZZZZZZZZ`);
    await student.getByRole("checkbox", { name: /I agree/ }).check();
    await student.getByRole("button", { name: "Join assessment" }).click();
    await expect(student.getByRole("main").getByRole("alert")).toContainText("No classroom session has that code");
    const code = await createLobby(teacher);
    await student.goto(`${origin}/student/${code}`);
    await join(student, "English");
    const studentState = `**/api/v1/sessions/${code}/student/state`;
    await student.route(studentState, (route) => route.abort());
    await expect(student.getByRole("main").getByRole("alert")).toContainText("Could not connect");
    await student.unroute(studentState);
    await student.getByRole("button", { name: "Try again" }).click();
    await expect(student.getByRole("main").getByRole("alert")).toHaveCount(0);
    await teacher.getByRole("button", { name: "Delete session" }).click();
    await teacher.getByRole("button", { name: "Confirm deletion" }).click();
    await expect(teacher.getByRole("heading", { name: "Session deleted" })).toBeVisible();
    await expect(student.getByRole("main").getByRole("alert")).toContainText("expired or was deleted");
    await expect(student.getByRole("link", { name: "Use a different code" })).toBeVisible();
  } finally {
    await Promise.all([teacherContext.close(), studentContext.close()]);
  }
});
