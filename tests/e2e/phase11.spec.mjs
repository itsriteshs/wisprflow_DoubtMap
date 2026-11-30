import { expect, test, webkit } from "@playwright/test";

test("WebKit supports a keyless round and fallback when browser storage is denied", async () => {
  const browser = await webkit.launch();
  const teacherContext = await browser.newContext({ baseURL: "http://localhost:3000", viewport: { width: 390, height: 844 } });
  const studentContext = await browser.newContext({ baseURL: "http://localhost:3000", viewport: { width: 320, height: 720 } });
  await teacherContext.addInitScript(() => {
    Storage.prototype.setItem = () => { throw new DOMException("Storage not allowed", "SecurityError"); };
  });
  await studentContext.addInitScript(() => {
    Storage.prototype.setItem = () => { throw new DOMException("Storage not allowed", "SecurityError"); };
  });
  try {
    const teacher = await teacherContext.newPage();
    const student = await studentContext.newPage();
    await teacher.goto("/teacher/new");
    await teacher.getByLabel("Topic", { exact: true }).selectOption("newton_laws_of_motion");
    await teacher.getByLabel("Net force", { exact: true }).check();
    await teacher.getByLabel("Assessment mode").selectOption("OPEN");
    await teacher.getByRole("button", { name: "Preview assessment" }).click();
    await teacher.getByRole("button", { name: "Confirm and create lobby" }).click();
    await expect(teacher.getByText(/Browser storage is unavailable/)).toBeVisible();
    const join = await teacher.getByRole("link", { name: "Student joining URL" }).getAttribute("href");
    await student.goto(join);
    await student.getByRole("checkbox", { name: /I agree to join/ }).check();
    await student.getByRole("button", { name: "Join assessment" }).click();
    await expect(student.getByText(/Browser storage is unavailable/)).toBeVisible();
    await teacher.getByRole("button", { name: "Start assessment" }).click();
    await expect(student.getByRole("region", { name: "Optional reflection" })).toBeVisible();
    await student.getByRole("button", { name: "Use text instead" }).click();
    await student.getByLabel("Transcript text").fill("In a balanced system the net force is zero. I'm not sure about the cart.");
    await student.getByRole("button", { name: "Confirm text" }).click();
    await expect(student.getByText("Your reflection was saved.")).toBeVisible();
    await expect(teacher.getByText(/1 reflections submitted/)).toBeVisible();
    for (const page of [teacher, student]) {
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    }
    await teacher.getByRole("button", { name: "End assessment" }).click();
    await expect(student.getByRole("region", { name: "Private learning recap" })).toBeVisible();
    await teacher.getByRole("button", { name: "Delete session" }).click();
    await teacher.getByRole("button", { name: "Confirm deletion" }).click();
    await expect(teacher.getByRole("heading", { name: "Session deleted" })).toBeVisible();
  } finally {
    await browser.close();
  }
});
