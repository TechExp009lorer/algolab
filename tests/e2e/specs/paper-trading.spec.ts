/**
 * Paper-trading lifecycle on the deterministic *simulated* feed (an explicitly labeled test feed):
 * create -> start (warm-up) -> pause -> resume -> stop (capital returned to the main account).
 * Requires the Celery worker and scheduler to be running.
 */
import { expect, test } from "@playwright/test";

import { choose } from "./helpers";

test("create, start, pause, resume and stop a paper-trading session", async ({ page }) => {
  await page.goto("/dashboard");
  await page.getByRole("link", { name: "Paper Trading" }).first().click();
  await choose(page, "Live market data", /Simulated feed/);
  await expect(page.getByText("SIMULATED FEED").first()).toBeVisible();
  await page.getByLabel("Fast SMA period").fill("3");
  await page.getByLabel("Slow SMA period").fill("8");
  await page.getByLabel("Virtual capital (USD)").fill("25000");
  await page.getByLabel("Session name (optional)").fill("E2E simulated session");
  await page.getByRole("button", { name: "Create session" }).click();

  await expect(page).toHaveURL(/\/paper\/[0-9a-f-]{36}$/);
  await expect(page.getByRole("heading", { name: /E2E simulated session/ })).toBeVisible();
  // the worker loads warm-up history and switches the session to running
  await expect(page.getByText("Warm-up complete").first()).toBeVisible({ timeout: 45_000 });
  await expect(page.getByText("Running").first()).toBeVisible();
  await expect(page.getByText("Fresh").first()).toBeVisible();

  // capital is reserved from the main account
  await page.goto("/portfolio");
  await expect(page.getByText("Reserved in sessions")).toBeVisible();
  await expect(page.getByText("$75,000.00").first()).toBeVisible();
  await page.goBack();

  await page.getByRole("button", { name: "Pause" }).click();
  await expect(page.getByText("Paused").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Resume" })).toBeVisible();
  await page.getByRole("button", { name: "Resume" }).click();
  await expect(page.getByRole("button", { name: "Pause" })).toBeVisible();

  await page.getByRole("button", { name: "Stop" }).click();
  await page.getByRole("button", { name: "Stop session" }).click();
  await expect(page.getByText("Stopped").first()).toBeVisible();
  await expect(page.getByText("released to main account")).toBeVisible({ timeout: 30_000 });

  // events document every lifecycle step
  for (const text of ["Session created", "Session started", "Session paused", "Session resumed", "Session stopped by user"]) {
    await expect(page.getByText(text, { exact: false }).first()).toBeVisible();
  }
  await page.goto("/portfolio");
  await expect(page.getByText("Virtual cash ledger")).toBeVisible();
  await expect(page.getByText("Release In").first()).toBeVisible();
});
