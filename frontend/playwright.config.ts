import { defineConfig, devices } from "@playwright/test";

// Needs the full stack: `python scripts/dev.py --llm mock` (add --built to test the production build).
export default defineConfig({
  testDir: "e2e",
  workers: 2,
  timeout: 45_000,
  expect: { timeout: 10_000 },
  reporter: "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    // E2E_CHANNEL=chrome or msedge uses an installed browser; otherwise run `npx playwright install chromium`.
    channel: process.env.E2E_CHANNEL,
    trace: "retain-on-failure",
  },
  projects: [
    { name: "setup", testMatch: /setup\.ts/ },
    {
      name: "chromium",
      testMatch: /.*\.spec\.ts/,
      dependencies: ["setup"],
      use: { ...devices["Desktop Chrome"], storageState: "test-results/session.json" },
    },
  ],
});
