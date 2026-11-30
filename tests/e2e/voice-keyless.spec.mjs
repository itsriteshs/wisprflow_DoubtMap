import { expect, test } from "@playwright/test";

test("keyless teacher can confirm text without opening the microphone", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, "speechSynthesis", { value: undefined, configurable: true });
  });
  await page.goto("/teacher/new");
  await expect(page.getByText("Microphone transcription is unavailable in this mode. Use text instead.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Start microphone" })).toHaveCount(0);
  await page.getByRole("button", { name: "Use text instead" }).click();
  await page.getByLabel("Transcript text").fill("Check slow start for two minutes.");
  await page.getByRole("button", { name: "Confirm text" }).click();
  await expect(page.getByRole("heading", { name: "Confirmed draft instruction" })).toBeVisible();
  await expect(page.getByText("Check slow start for two minutes.", { exact: true })).toBeVisible();
  await expect(page.getByText("No matching speech voice is available on this browser. Read the text above.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Replay" })).toBeDisabled();
  await expect(page.getByLabel("Topic", { exact: true })).toHaveValue("tcp_congestion_control");
  await expect(page.getByRole("heading", { name: "Assessment preview" })).toBeVisible();
});
