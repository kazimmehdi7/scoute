import { defineConfig, devices } from "@playwright/test";

/** Runs the built web app and the real API in demo mode, with a new database every time. */
export default defineConfig({
  testDir: "e2e",
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  use: { baseURL: "http://localhost:3000", launchOptions: { executablePath: process.env.CHROMIUM_PATH } },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "phone", use: { ...devices["Pixel 7"] } },
  ],
  webServer: [
    {
      command: "rm -f e2e.db && python -m uvicorn app.main:app --port 8000",
      cwd: "../engine",
      env: { DATABASE_URL: "sqlite:///./e2e.db", SCOUTE_DEMO: "true" },
      url: "http://localhost:8000/api/health",
    },
    { command: "npx next start -p 3000", url: "http://localhost:3000" },
  ],
});
