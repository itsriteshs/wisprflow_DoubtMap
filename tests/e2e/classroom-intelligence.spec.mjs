import { expect, test } from "@playwright/test";

import { settledAnswer } from "./answer-receipt.mjs";

async function answer(page, text) {
  await page.getByRole("button", { name: "Use text instead" }).click();
  await page.getByLabel("Transcript text").fill(text);
  const result = page.waitForResponse((response) => response.url().endsWith("/answer"));
  await page.getByRole("button", { name: "Confirm text" }).click();
  return settledAnswer(page, await result);
}

test("classroom evidence changes later assignments and the teacher's live plan", async ({ browser }) => {
  const teacherBrowser = await browser.newContext();
  const teacher = await teacherBrowser.newPage();
  const participants = [];
  try {
    await teacher.goto("/teacher/new");
    await teacher.getByLabel("Topic", { exact: true }).selectOption("tcp_congestion_control");
    await teacher.getByLabel("Slow start", { exact: true }).check();
    await teacher.getByRole("button", { name: "Preview assessment" }).click();
    await teacher.getByRole("button", { name: "Confirm and create lobby" }).click();
    const joinUrl = await teacher.getByRole("link", { name: "Student joining URL" }).getAttribute("href");
    const dashboard = teacher.getByRole("region", { name: "Classroom intelligence" });
    const details = dashboard.getByRole("region", { name: "Concept detail" });
    await expect(details.getByText(/Not tested · No classified responses/)).toBeVisible();

    async function join() {
      const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
      const page = await context.newPage();
      participants.push(context);
      await page.goto(joinUrl);
      await page.getByRole("checkbox", { name: /I agree to join/ }).check();
      // Waiting for the response ties the observed question to this exact browser context.
      const assigned = page.waitForResponse((response) => response.url().endsWith("/next"));
      await page.getByRole("button", { name: "Join assessment" }).click();
      return { page, context, assigned };
    }

    const learners = await Promise.all(Array.from({ length: 6 }, () => join()));
    await expect(teacher.getByTestId("participant-count")).toHaveText("Participants joined 6");
    await teacher.getByRole("button", { name: "Start assessment" }).click();
    const allocated = await Promise.all(learners.map(async (learner) => ({
      ...learner, state: (await (await learner.assigned).json()).assignment,
    })));
    const slow = allocated.filter(({ state }) => state.concept_id === "slow_start");
    expect(slow).toHaveLength(2);
    expect(allocated.filter(({ state }) => state.concept_id === "threshold")).toHaveLength(2);
    expect(allocated.filter(({ state }) => state.concept_id === "cwnd")).toHaveLength(2);
    await dashboard.getByRole("button", { name: "Slow start", exact: true }).click();

    for (const item of slow) {
      const probe = await answer(item.page, "It doubles until packet loss happens.");
      expect(probe.state).toBe("FOLLOWUP");
      await expect(item.page.getByRole("heading", { name: "Follow-up question" })).toBeVisible();
      const next = item.page.waitForResponse((response) => response.url().endsWith("/next"));
      expect((await answer(item.page, "It continues doubling even after the threshold.")).state).toBe("COMPLETE");
      const later = (await (await next).json()).assignment;
      expect(later.concept_id).toBe("threshold");
    }

    const correct = allocated.find(({ state }) => state.concept_id === "cwnd");
    expect((await answer(correct.page, "The sender limits outstanding data according to network congestion.")).state).toBe("COMPLETE");
    await expect(details.getByRole("heading", { name: "Slow start", exact: true })).toBeVisible();
    await expect(details.getByText("2 of 2 classified responses demonstrated a misconception.")).toBeVisible();
    await expect(details.getByText(/2 \/ 2 classified · Limited evidence/)).toBeVisible();
    await dashboard.getByText("Investigation decisions", { exact: true }).click();
    await expect(dashboard.getByText(/PREREQUISITE/)).toBeVisible();
    await expect(dashboard.getByRole("region", { name: "Understanding by concept" })).toBeVisible();

    const newcomer = await join();
    const verified = (await (await newcomer.assigned).json()).assignment;
    expect(verified.question_id).toBe("slow_start_followup");
    await expect(dashboard.getByText(/VERIFY/)).toBeVisible();
    const dashboardUrl = new URL(learners[0].page.url());
    const [, , code] = dashboardUrl.pathname.split("/");
    const studentToken = await learners[0].page.evaluate((value) =>
      localStorage.getItem(`doubtmap.v1.student.${value}`), code);
    const roundResponse = await learners[0].context.request.get(`/api/v1/sessions/${code}/student/state`, {
      headers: { Authorization: `Bearer ${studentToken}` },
    });
    const { round_state: round } = await roundResponse.json();
    const path = `/api/v1/sessions/${code}/rounds/${round.round_id}/dashboard`;
    expect((await learners[0].context.request.get(path, {
      headers: { Authorization: `Bearer ${studentToken}` },
    })).status()).toBe(403);
    expect(await teacher.locator(".react-flow__node").count()).toBe(3);
    await dashboard.getByRole("button", { name: "Slow-start threshold", exact: true }).click();
    await expect(details.getByText(/Possible prerequisite gap suggested by 2 independent/)).toBeVisible();
    await expect(details.getByText(/No supported misconceptions for this concept yet/)).toBeVisible();

    await teacher.route("**/dashboard", (route) => route.abort("internetdisconnected"), { times: 1 });
    await expect(teacher.getByText(/Connection interrupted/)).toBeVisible();
    await expect(details.getByRole("heading", { name: "Slow-start threshold" })).toBeVisible();
    await teacher.getByRole("button", { name: "Try again" }).click();
    await expect(teacher.getByText(/Connection interrupted/)).toHaveCount(0);
    await expect(details.getByRole("heading", { name: "Slow-start threshold" })).toBeVisible();

    await teacher.getByRole("button", { name: "Use text instead" }).click();
    await teacher.getByLabel("Transcript text").fill("I have five minutes left. What should I explain again?");
    const planned = teacher.waitForResponse((response) => response.url().endsWith("/intervention"));
    await teacher.getByRole("button", { name: "Confirm text" }).click();
    const plan = await (await planned).json();
    expect(plan.minutes).toBe(5);
    expect(plan.steps.some((item) => item.affected_count === 2)).toBe(true);
    expect(plan.planned_minutes).toBeLessThanOrEqual(5);
    await expect(teacher.getByRole("heading", { name: "5-minute teaching plan" })).toBeVisible();
    await teacher.getByLabel("Teaching time (minutes)").fill("1");
    await teacher.getByRole("button", { name: "Get teaching plan" }).click();
    await expect(teacher.getByText("No approved activity fits this time budget.")).toBeVisible();

    await teacher.getByRole("button", { name: "End assessment" }).click();
    await expect(teacher.getByText("Assessment complete", { exact: true })).toBeVisible();
    await teacher.reload();
    await expect(teacher.getByText("Assessment complete", { exact: true })).toBeVisible();
    await teacher.getByRole("button", { name: "Slow start", exact: true }).click();
    await expect(details.getByText("2 of 2 classified responses demonstrated a misconception.")).toBeVisible();
    await teacher.setViewportSize({ width: 390, height: 844 });
    expect(await teacher.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await correct.page.reload();
    await expect(correct.page.getByText("The assessment has ended.")).toBeVisible();
  } finally {
    await Promise.all([teacherBrowser.close(), ...participants.map((context) => context.close())]);
  }
});
