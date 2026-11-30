import { expect, test } from "@playwright/test";

async function confirmText(page, text, endpoint) {
  await page.getByRole("button", { name: "Use text instead" }).click();
  await page.getByLabel("Transcript text").fill(text);
  const response = page.waitForResponse((reply) => reply.url().endsWith(endpoint) && reply.request().method() === "POST");
  await page.getByRole("button", { name: "Confirm text" }).click();
  const reply = await response;
  expect(reply.status()).toBe(200);
  return reply.json();
}

test("evidence selects a TCP simulation and a returning student supplies matched follow-up evidence", async ({ browser }) => {
  const teacherContext = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const studentContext = await browser.newContext();
  const teacher = await teacherContext.newPage();
  const student = await studentContext.newPage();
  try {
    await teacher.goto("/teacher/new");
    await teacher.getByLabel("Topic", { exact: true }).selectOption("tcp_congestion_control");
    await teacher.getByLabel("Slow start", { exact: true }).check();
    await teacher.getByRole("button", { name: "Preview assessment" }).click();
    await teacher.getByRole("button", { name: "Confirm and create lobby" }).click();
    const invitation = teacher.getByRole("link", { name: "Student joining URL" });
    await expect(teacher.getByRole("img", { name: "Student joining QR code" })).toBeVisible();
    const link = await invitation.getAttribute("href");
    const code = new URL(link).pathname.split("/").at(-1);
    const studentState = (credential) => studentContext.request.get(`/api/v1/sessions/${code}/student/state`, {
      headers: { Authorization: `Bearer ${credential}` },
    });
    await student.goto(link);
    await student.getByRole("checkbox", { name: /I agree to join/ }).check();
    await student.getByRole("button", { name: "Join assessment" }).click();
    await expect(teacher.getByTestId("participant-count")).toHaveText("Participants joined 1");
    const studentToken = await student.evaluate((id) => localStorage.getItem(`doubtmap.v1.student.${id}`), code);
    const original = await (await studentState(studentToken)).json();
    const first = student.waitForResponse((response) => response.url().endsWith("/next"));
    await teacher.getByRole("button", { name: "Start assessment", exact: true }).click();
    const initialQuestion = (await (await first).json()).assignment;
    expect(initialQuestion.concept_id).toBe("slow_start");
    expect((await confirmText(student, "It doubles until packet loss happens.", "/answer")).state).toBe("FOLLOWUP");
    expect((await confirmText(student, "It continues doubling even after the threshold.", "/answer")).state).toBe("COMPLETE");

    await teacher.getByRole("button", { name: "End assessment" }).click();
    await expect(teacher.getByText("Assessment complete", { exact: true })).toBeVisible();
    await expect(student.getByText(/Your understanding check is complete/)).toBeVisible();
    await teacher.getByRole("button", { name: "Get teaching plan" }).click();
    await teacher.getByRole("button", { name: "Demonstrate this finding" }).click();
    const simulator = teacher.getByRole("region", { name: "TCP congestion window simulation" });
    await expect(simulator.getByText(/1 supporting participant · Limited evidence/)).toBeVisible();
    await expect(simulator.getByLabel("Threshold (segments)")).toHaveValue("16");
    const thresholdIntent = await confirmText(teacher, "Change the threshold to eight.", "/teacher/intent");
    expect(thresholdIntent.threshold).toBe(8);
    await expect(simulator.getByLabel("Threshold (segments)")).toHaveValue("16");
    await teacher.getByRole("button", { name: "Confirm simulation changes" }).click();
    await expect(simulator.getByLabel("Threshold (segments)")).toHaveValue("8");
    await expect(simulator.getByText(/One RTT later it reaches 9 segments and the incorrect model predicts 16/)).toBeVisible();
    expect((await confirmText(teacher, "Hide the incorrect behavior.", "/teacher/intent")).show_misconception).toBe(false);
    await teacher.getByRole("button", { name: "Confirm simulation changes" }).click();
    await expect(simulator.getByLabel("Show incorrect curve")).not.toBeChecked();
    await expect(simulator.getByText("Incorrect behavior", { exact: true })).toHaveCount(0);
    expect((await confirmText(teacher, "Set the threshold to seven.", "/teacher/intent")).action).toBe("CLARIFY");
    await teacher.reload();
    await teacher.getByRole("button", { name: "Open TCP simulation" }).click();
    await expect(simulator.getByLabel("Threshold (segments)")).toHaveValue("8");
    await expect(simulator.getByLabel("Show incorrect curve")).not.toBeChecked();
    await expect(simulator.getByText(/simplified TCP teaching model assumes no packet loss/)).toBeVisible();
    await simulator.getByLabel("Threshold (segments)").selectOption("32");
    await teacher.getByRole("button", { name: "Confirm simulation changes" }).click();
    await expect(simulator.getByLabel("Threshold (segments)")).toHaveValue("32");
    await expect(simulator.getByText(/One RTT later it reaches 33 segments/)).toBeVisible();
    expect(await teacher.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await simulator.getByRole("button", { name: "Back to concept map" }).click();
    await expect(simulator).toHaveCount(0);

    const intent = await confirmText(teacher, "Test slow start again for one minute.", "/teacher/intent");
    expect(intent.action).toBe("START_REASSESSMENT");
    await expect(teacher.getByRole("button", { name: "Confirm and create follow-up lobby" })).toBeVisible();
    await expect(student.getByRole("button", { name: "Join follow-up check" })).toHaveCount(0);
    await teacher.getByRole("button", { name: "Confirm and create follow-up lobby" }).click();
    const report = teacher.getByRole("region", { name: "Matched reassessment comparison" });
    await expect(report.getByText(/insufficient matched classified evidence/)).toBeVisible();
    await student.getByRole("button", { name: "Join follow-up check" }).click();
    await expect(student.getByText(/Waiting for your teacher/)).toBeVisible();
    await expect(teacher.getByTestId("participant-count")).toHaveText("Participants joined 1");
    const returning = await (await studentState(studentToken)).json();
    expect(returning.participant_id).toBe(original.participant_id);
    expect(returning.language).toBe(original.language);
    expect(returning.round_state.round_id).not.toBe(original.round_state.round_id);
    expect(returning.round_state.deadline_at).toBeNull();
    expect((await confirmText(teacher, "Begin the assessment.", "/teacher/intent")).action).toBe("START_ROUND");
    await expect(student.getByText(/Waiting for your teacher/)).toBeVisible();
    const questionReceived = student.waitForResponse((response) => response.url().endsWith("/next"));
    await teacher.getByRole("button", { name: "Confirm and start timer" }).click();
    await expect(student.getByText("Assessment in progress.", { exact: true })).toBeVisible();
    const newQuestion = (await (await questionReceived).json()).assignment;
    expect(newQuestion.concept_id).toBe(initialQuestion.concept_id);
    expect(newQuestion.question_id).toBe("slow_start_reassess");
    expect(newQuestion.question_text).not.toBe(initialQuestion.question_text);
    const active = await (await studentState(studentToken)).json();
    expect(active.round_state.deadline_at).toBe(newQuestion.deadline_at);
    expect((await confirmText(student, "It grows exponentially until it reaches the threshold.", "/answer")).state).toBe("COMPLETE");
    await expect(report.getByText("1 matched classified participants · Limited matched sample")).toBeVisible();
    await expect(report.getByText(/0\/1 \(0%\).*1\/1 \(100%\)/)).toBeVisible();
    await expect(report.getByText(/1 misconception to understood/)).toBeVisible();
    await teacher.getByRole("button", { name: "End assessment" }).click();
    await expect(report.getByText(/Final results/)).toBeVisible();
    const forbidden = await studentContext.request.get(
      `/api/v1/sessions/${code}/rounds/${returning.round_state.round_id}/comparison`,
      { headers: { Authorization: `Bearer ${studentToken}` } });
    expect(forbidden.status()).toBe(403);
    await teacher.getByRole("button", { name: "Initial assessment map" }).click();
    await expect(report).toHaveCount(0);
    const map = teacher.getByRole("region", { name: "Classroom intelligence" });
    await map.getByRole("button", { name: "Slow start", exact: true }).click();
    await expect(map.getByText(/1 of 1 classified responses demonstrated a misconception/)).toBeVisible();
    await teacher.getByRole("button", { name: "Follow-up assessment map" }).click();
    await expect(report.getByText(/Final results/)).toBeVisible();
  } finally {
    await Promise.all([teacherContext.close(), studentContext.close()]);
  }
});
