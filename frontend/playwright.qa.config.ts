import { defineConfig, devices } from "@playwright/test";

const executablePath = process.env.TEST_BROWSER_EXE;
const chromiumLaunch = executablePath ? { executablePath } : undefined;

export default defineConfig({
  testDir: "./tests/qa",
  timeout: 35000,
  workers: 1,
  use: { baseURL: process.env.TEST_BASE_URL || "http://localhost:8080", trace: "retain-on-failure" },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"], launchOptions: chromiumLaunch } },
    { name: "mobile-chromium", use: { ...devices["Pixel 7"], defaultBrowserType: "chromium", launchOptions: chromiumLaunch } },
    ...(process.env.QA_ALL_ENGINES === "1" ? [
      { name: "firefox", use: { ...devices["Desktop Firefox"] } },
      { name: "webkit", use: { ...devices["Desktop Safari"] } },
    ] : []),
  ],
});
