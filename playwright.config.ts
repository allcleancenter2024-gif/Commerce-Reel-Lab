import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/e2e",
  workers: 1,
  timeout: 60000,
  expect: { timeout: 15000 },
  reporter: "line",
  outputDir: ".local/browser-tests",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:8011",
    browserName: "chromium",
    trace: "off",
    video: "off",
    screenshot: "off",
  },
});
