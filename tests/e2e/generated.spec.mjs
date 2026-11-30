import { expect, test } from "@playwright/test";

test("fixture lesson notes create a private editable topic and an explicitly approved classroom", async ({ browser }) => {
  const teacherContext = await browser.newContext();
  const studentContext = await browser.newContext();
  try {
    const teacher = await teacherContext.newPage();
    const student = await studentContext.newPage();
    await teacher.goto("/teacher/new");
    await teacher.getByText("Draft a custom topic", { exact: true }).click();
    await teacher.getByRole("textbox", { name: "Lesson description", exact: true }).fill("I explained deadlocks and circular wait for three minutes for 23 students.");
    await teacher.getByLabel("AI access code").fill(process.env.DOUBTMAP_TEST_INVITE);
    const generate = teacher.getByRole("button", { name: "Generate draft for review" });
    await expect(generate).toBeDisabled();
    await teacher.getByRole("checkbox", { name: /Share this lesson description/ }).check();
    await generate.click();
    await expect(teacher.getByRole("heading", { name: "Assessment preview" })).toBeVisible();
    await expect(teacher.getByText("Deadlocks · 180 seconds · 23 expected")).toBeVisible();
    await expect(teacher.getByText("Resource holding (prerequisite)", { exact: true })).toBeVisible();
    await expect(teacher.getByText("Lobby open", { exact: true })).toHaveCount(0);
    await teacher.getByRole("button", { name: "Edit proposed content" }).click();
    const editor = teacher.getByLabel("Draft content (JSON)");
    const lesson = JSON.parse(await editor.inputValue());
    lesson.title = "Approved deadlock workshop";
    await editor.fill(JSON.stringify(lesson, null, 2));
    await teacher.getByRole("button", { name: "Save and review edits" }).click();
    await expect(teacher.getByText("Approved deadlock workshop · 180 seconds · 23 expected")).toBeVisible();
    await teacher.getByRole("button", { name: "Confirm and create lobby" }).click();
    const link = await teacher.getByRole("link", { name: "Student joining URL" }).getAttribute("href");
    await student.goto(link);
    await student.getByLabel("Language preference").selectOption("ta");
    await student.getByRole("checkbox", { name: /I agree to join/ }).check();
    await student.getByRole("button", { name: "Join assessment" }).click();
    await teacher.getByRole("button", { name: "Start assessment" }).click();
    await expect(student.getByText(lesson.concepts[1].initial)).toBeVisible();
    await expect(student.getByText(/This question is available in English/)).toBeVisible();
    await expect(student.getByText(lesson.concepts[1].rubric)).toHaveCount(0);
    await teacher.getByRole("button", { name: "Delete session" }).click();
    await teacher.getByRole("button", { name: "Confirm deletion" }).click();
    await expect(teacher.getByRole("heading", { name: "Session deleted" })).toBeVisible();
  } finally {
    await teacherContext.close();
    await studentContext.close();
  }
});
