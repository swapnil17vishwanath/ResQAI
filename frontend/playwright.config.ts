import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/e2e",
  retries: process.env.CI ? 1 : 0,
  use: {
    baseURL: process.env.TEST_BASE_URL || "http://localhost:8080",
    trace: "retain-on-failure",
    launchOptions: process.env.TEST_BROWSER_EXE ? { executablePath: process.env.TEST_BROWSER_EXE } : undefined,
  },
});
