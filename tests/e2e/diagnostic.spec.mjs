import { writeFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";

import { settledAnswer } from "./answer-receipt.mjs";

const cases = [
  { texts: ["Cwnd grows exponentially until it reaches the threshold."], outcome: "UNDERSTOOD" },
  { texts: ["It doubles until packet loss happens.", "It continues doubling."], outcome: "MISCONCEPTION" },
  { texts: ["I don't know.", "Maybe packets.", "I'm not sure."], outcome: "INSUFFICIENT" },
];

test("keyless diagnostic journeys persist confirmed evidence and restore questions", async ({ browser }) => {
  const verification = [];
  for (const scenario of cases) {
    const teacherContext = await browser.newContext();
    const studentContext = await browser.newContext();
    try {
      const teacher = await teacherContext.newPage();
      const student = await studentContext.newPage();
      await teacher.goto("/teacher/new");
      await teacher.getByLabel("Topic", { exact: true }).selectOption("tcp_congestion_control");
      await teacher.getByLabel("Slow start", { exact: true }).check();
      await teacher.getByRole("button", { name: "Preview assessment" }).click();
      await teacher.getByRole("button", { name: "Confirm and create lobby" }).click();
      const link = await teacher.getByRole("link", { name: "Student joining URL" }).getAttribute("href");
      await student.goto(link);
      await student.getByRole("checkbox", { name: /I agree to join/ }).check();
      await student.getByRole("button", { name: "Join assessment" }).click();
      await expect(teacher.getByTestId("participant-count")).toHaveText("Participants joined 1");
      await teacher.getByRole("button", { name: "Start assessment" }).click();
      await expect(student.getByText(/How does cwnd usually change in slow start/)).toBeVisible();
      await expect(student.getByRole("timer")).toBeVisible();

      let last;
      for (let index = 0; index < scenario.texts.length; index += 1) {
        await student.getByRole("button", { name: "Use text instead" }).click();
        await student.getByLabel("Transcript text").fill(scenario.texts[index]);
        if (scenario.outcome === "UNDERSTOOD") {
          const conversation = student.getByRole("region", { name: "Assessment question" });
          await student.route("**/assignments/*/answer", (route) => route.abort("internetdisconnected"), { times: 1 });
          await conversation.getByRole("button", { name: "Confirm text" }).click();
          await expect(conversation.getByRole("alert")).toContainText("Could not connect");
          let release;
          const pendingNetwork = new Promise((resolve) => { release = resolve; });
          await student.route("**/assignments/*/answer", async (route) => {
            await pendingNetwork;
            await route.continue();
          }, { times: 1 });
          const received = student.waitForResponse((response) => response.url().endsWith("/answer"));
          await conversation.getByRole("button", { name: "Try again" }).click();
          try {
            await expect(student.getByText(/Checking it…/)).toBeVisible();
            await expect(student.getByRole("button", { name: "Skip question" })).toBeDisabled();
          } finally {
            release();
          }
          last = await received;
          const receipt = await settledAnswer(student, last);
          expect(receipt.state).toBe("COMPLETE");
          await expect(student.getByText(/Thank you for participating/)).toHaveCount(0);
          continue;
        }
        const received = student.waitForResponse((response) => response.url().endsWith("/answer"));
        await student.getByRole("button", { name: "Confirm text" }).evaluate((button) => {
          button.click();
          button.click();
        });
        last = await received;
        const data = await settledAnswer(student, last);
        expect(JSON.stringify(data)).not.toMatch(/SS_LOSS_ONLY|MISCONCEPTION|rubric|evidence_refs/);
        if (index < scenario.texts.length - 1) {
          expect(data.state).toBe("FOLLOWUP");
          await expect(student.getByRole("heading", { name: "Follow-up question" })).toBeVisible();
          await student.reload();
          await expect(student.getByText(data.assignment.question_text, { exact: true })).toBeVisible();
        } else {
          expect(data.state).toBe("COMPLETE");
          if (data.participant_complete) {
            await expect(student.getByRole("heading", { name: "Understanding check complete" })).toBeVisible();
            await expect(student.getByText(/Thank you for participating/)).toBeVisible();
          } else {
            await expect(student.getByRole("heading", { name: "Assessment question" })).toBeVisible();
            await expect(student.getByText(/Thank you for participating/)).toHaveCount(0);
          }
        }
      }
      const request = last.request();
      const authorization = await request.headerValue("authorization");
      const duplicate = await studentContext.request.post(request.url(), {
        data: request.postDataJSON(), headers: { authorization },
      });
      expect(duplicate.status()).toBe(200);
      verification.push({
        assignment: new URL(request.url()).pathname.split("/").at(-2), outcome: scenario.outcome,
        turns: scenario.texts.length,
      });
      const nextQuestion = student.waitForResponse((response) => response.url().endsWith("/next"));
      await student.reload();
      expect(await (await nextQuestion).json()).toMatchObject({ state: "ASSIGNED", assignment: { turn_index: 0 } });

      await teacher.getByRole("button", { name: "End assessment" }).click();
      await expect(student.getByText("The assessment has ended.")).toBeVisible();
      await expect(student.getByRole("button", { name: "Use text instead" })).toHaveCount(0);
      const rejected = await studentContext.request.post(request.url(), {
        data: { ...request.postDataJSON(), attempt_id: crypto.randomUUID() }, headers: { authorization },
      });
      expect(rejected.status()).toBe(410);
    } finally {
      await teacherContext.close();
      await studentContext.close();
    }
  }
  await writeFile("/control/diagnostic-expected.json", JSON.stringify(verification));
});
