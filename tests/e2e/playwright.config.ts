import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests run against a fully started stack (web + API + worker + scheduler + Postgres +
 * Redis), e.g. `docker compose up -d` or the local dev processes. See README → "Running tests".
 *
 * A setup project registers one user per run and shares its session with the main suite; the auth
 * spec registers its own user to exercise sign-up, sign-out and sign-in.
 */
const AUTH_FILE = "playwright/.auth/user.json";

export default defineConfig({
  testDir: "./specs",
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3100",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    acceptDownloads: true,
  },
  projects: [
    { name: "setup", testMatch: /global\.setup\.ts/ },
    {
      name: "app",
      use: { ...devices["Desktop Chrome"], storageState: AUTH_FILE },
      dependencies: ["setup"],
      testIgnore: [/auth\.spec\.ts/, /global\.setup\.ts/],
    },
    { name: "auth", use: { ...devices["Desktop Chrome"] }, testMatch: /auth\.spec\.ts/ },
  ],
});
