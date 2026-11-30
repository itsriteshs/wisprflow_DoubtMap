import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  timeout: 100_000,
  expect: { timeout: 12_000 },
  workers: 1,
  reporter: "list",
  use: { browserName: "chromium", baseURL: process.env.DOUBTMAP_BASE_URL ?? "http://localhost:3000" },
});
