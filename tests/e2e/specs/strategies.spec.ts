/** Strategy-level validation for RSI and MACD on deterministic demo data. */
import { expect, test } from "@playwright/test";

import { choose } from "./helpers";

for (const strategy of [
  { id: "rsi_reversion", name: "RSI Mean Reversion", param: "RSI period" },
  { id: "macd_crossover", name: "MACD Crossover", param: "Signal EMA period" },
]) {
  test(`${strategy.name} backtest produces fills, indicator panes and metrics`, async ({ page }) => {
    await page.goto(`/backtests/new?strategy=${strategy.id}`);
    await expect(page.getByLabel(strategy.param)).toBeVisible();
    await choose(page, "Instrument", /ETH-USD/);
    await choose(page, "Data source", /Demo data/);
    await choose(page, "Candle interval", "1 day");
    await page.getByLabel("Start date").fill("2022-01-01");
    await page.getByLabel("End date").fill("2025-06-30");
    await page.getByRole("button", { name: "Run backtest" }).click();
    await expect(page.getByText("Completed").first()).toBeVisible({ timeout: 60_000 });
    const markerText = await page.getByTestId("marker-count").innerText();
    expect(Number(markerText.split(" ")[0])).toBeGreaterThanOrEqual(2);
    await expect(page.getByText("Strategy vs buy & hold", { exact: true })).toBeVisible();
    await expect(page.getByText("Profit factor").first()).toBeVisible();
    await expect(page.getByText("Sharpe ratio").first()).toBeVisible();
  });
}

test("invalid parameters are rejected before submission", async ({ page }) => {
  await page.goto("/backtests/new?strategy=macd_crossover");
  await page.getByLabel("Fast EMA period").fill("40");
  await page.getByLabel("Slow EMA period").fill("26");
  await page.getByRole("button", { name: "Run backtest" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Fast EMA period must be less than the slow EMA period." })).toBeVisible();
  await expect(page).toHaveURL(/\/backtests\/new/);
});
