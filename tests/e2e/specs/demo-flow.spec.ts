/**
 * The mandatory demonstration scenario (README → "Demo walkthrough"):
 * sign in → strategy explorer → Moving Average Crossover → BTC-USD DEMO DATA → 1d → $10,000 →
 * run → completed results → fills, chart markers, P&L, win rate, drawdown → trade history →
 * export → refresh → reopen the saved simulation and confirm the results persisted.
 */
import { readFileSync } from "node:fs";

import { expect, test } from "@playwright/test";

import { choose } from "./helpers";

test("demo scenario: Moving Average Crossover on BTC-USD demo data", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page.getByText("Portfolio value").first()).toBeVisible();

  // Strategy explorer -> choose Moving Average Crossover
  await page.getByRole("link", { name: "Strategies" }).first().click();
  const card = page.getByTestId("strategy-sma_crossover");
  await expect(card.getByText("BUY at the close of a completed candle")).toBeVisible();
  await card.getByRole("link", { name: "Backtest this strategy" }).click();
  await expect(page).toHaveURL(/\/backtests\/new\?strategy=sma_crossover/);

  // Configure: BTC-USD, demo data, 1 day, a historical range, $10,000
  await choose(page, "Instrument", /BTC-USD/);
  await choose(page, "Data source", /Demo data/);
  await choose(page, "Candle interval", "1 day");
  await expect(page.getByText("DEMO DATA").first()).toBeVisible();
  await page.getByLabel("Start date").fill("2022-01-01");
  await page.getByLabel("End date").fill("2024-12-31");
  await page.getByLabel("Starting capital (USD)").fill("10000");
  await page.getByLabel("Run name (optional)").fill("E2E demo MA crossover");
  await page.getByRole("button", { name: "Run backtest" }).click();

  // Completed simulation
  await expect(page).toHaveURL(/\/backtests\/[0-9a-f-]{36}$/);
  const resultUrl = page.url();
  await expect(page.getByText("Completed").first()).toBeVisible({ timeout: 60_000 });
  const netPnl = (await page.getByText("Net P&L").locator("xpath=../..").innerText()).split("\n")[1];
  await expect(page.getByText("Win rate").first()).toBeVisible();
  await expect(page.getByText("Max drawdown").first()).toBeVisible();

  // Chart markers correspond to executed fills
  const markerText = await page.getByTestId("marker-count").innerText();
  const markers = Number(markerText.split(" ")[0]);
  expect(markers).toBeGreaterThanOrEqual(2);
  await page.getByRole("tab", { name: /Fills/ }).click();
  await expect(page.getByRole("tab", { name: `Fills (${markers})` })).toBeVisible();
  const fillRows = page.getByRole("tabpanel").getByRole("row");
  await expect(fillRows.first()).toBeVisible();
  await expect(page.getByRole("tabpanel").getByText("BUY").first()).toBeVisible();
  await expect(page.getByRole("tabpanel").getByText("SELL").first()).toBeVisible();

  // Trades tab
  await page.getByRole("tab", { name: /Trades/ }).click();
  await expect(page.getByRole("tabpanel").getByRole("table")).toBeVisible();

  // Export trade history (CSV) — rows equal the fills
  await page.getByRole("button", { name: "Export" }).click();
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByTestId("export-trades.csv").click()]);
  const csv = readFileSync(await download.path(), "utf8").trim().split("\n");
  expect(csv[0]).toContain("fill_seq,order_seq,filled_at_utc,instrument");
  expect(csv.length - 1).toBe(markers);

  // Trade history page lists the same executions
  await page.getByRole("link", { name: "Trade History" }).first().click();
  await expect(page).toHaveURL(/\/trades$/);
  await expect(page.getByRole("heading", { name: "Trade history" })).toBeVisible();
  await expect(page.getByText("E2E demo MA crossover").first()).toBeVisible();

  // Refresh and reopen the saved simulation: results persist
  await page.reload();
  await page.getByRole("link", { name: "Backtests" }).first().click();
  await expect(page).toHaveURL(/\/backtests$/);
  await expect(page.getByRole("heading", { name: "Backtests" })).toBeVisible();
  await page.getByRole("link", { name: "E2E demo MA crossover" }).click();
  await expect(page).toHaveURL(resultUrl);
  await page.reload();
  await expect(page.getByText("Completed").first()).toBeVisible();
  const netPnlAfter = (await page.getByText("Net P&L").locator("xpath=../..").innerText()).split("\n")[1];
  expect(netPnlAfter).toBe(netPnl);
  await expect(page.getByTestId("marker-count")).toHaveText(markerText);
});
