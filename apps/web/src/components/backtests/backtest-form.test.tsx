import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { BacktestForm } from "@/components/backtests/backtest-form";
import { instruments, me, smaStrategy, sources } from "@/test/fixtures";
import { navigation } from "@/test/navigation";
import { mockApi, renderWithClient } from "@/test/utils";

const demoDataset = {
  id: "33333333-3333-3333-3333-333333333333",
  source_id: "demo",
  kind: "demo_fixture",
  label: "DEMO DATA · BTC-USD · 1d · v1",
  instrument: "BTC-USD",
  interval: "1d",
  version: "v1",
  candle_count: 1826,
  first_ts: "2021-01-01T00:00:00Z",
  last_ts: "2025-12-31T00:00:00Z",
  is_demo: true,
  owned: false,
  created_at: "2026-01-01T00:00:00Z",
};

function setup() {
  return mockApi([
    { match: /\/strategies$/, body: [smaStrategy] },
    { match: /\/instruments$/, body: instruments },
    { match: /\/market-data\/sources$/, body: sources },
    { match: /\/auth\/me$/, body: me },
    { match: /\/market-data\/datasets/, body: [demoDataset] },
    { method: "POST", match: /\/backtests$/, status: 202, body: { id: "44444444-4444-4444-4444-444444444444", status: "queued" } },
  ]);
}

describe("BacktestForm", () => {
  beforeEach(() => {
    navigation.push.mockReset();
    navigation.search = new URLSearchParams();
  });

  it("pre-fills defaults from the strategy definition and user settings", async () => {
    setup();
    renderWithClient(<BacktestForm />);
    expect(await screen.findByLabelText("Fast SMA period")).toHaveValue(20);
    expect(screen.getByLabelText("Slow SMA period")).toHaveValue(50);
    expect(screen.getByLabelText("Starting capital (USD)")).toHaveValue(10000);
    expect(screen.getByText("DEMO DATA")).toBeInTheDocument();
    // demo coverage drives the default date range (last two years of the dataset)
    await waitFor(() => expect(screen.getByLabelText("End date")).toHaveValue("2025-12-31"));
  });

  it("enforces strategy constraints and numeric ranges before submitting", async () => {
    const { calls } = setup();
    renderWithClient(<BacktestForm />);
    const user = userEvent.setup();
    const fast = await screen.findByLabelText("Fast SMA period");
    await user.clear(fast);
    await user.type(fast, "80");
    await user.clear(screen.getByLabelText("Starting capital (USD)"));
    await user.type(screen.getByLabelText("Starting capital (USD)"), "50");
    await user.click(screen.getByRole("button", { name: "Run backtest" }));
    expect(await screen.findByText("Fast SMA period must be less than the slow SMA period.", { selector: "[role=alert]" })).toBeInTheDocument();
    expect(screen.getByText("Minimum $100")).toBeInTheDocument();
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(0);
  });

  it("submits a valid configuration and opens the results page", async () => {
    const { calls } = setup();
    renderWithClient(<BacktestForm />);
    const user = userEvent.setup();
    const fast = await screen.findByLabelText("Fast SMA period");
    await user.clear(fast);
    await user.type(fast, "10");
    await waitFor(() => expect(screen.getByLabelText("End date")).toHaveValue("2025-12-31"));
    await user.click(screen.getByRole("button", { name: "Run backtest" }));
    await waitFor(() => expect(navigation.push).toHaveBeenCalledWith("/backtests/44444444-4444-4444-4444-444444444444"));
    const post = calls.find((c) => c.method === "POST");
    expect(post?.body).toMatchObject({
      strategy_id: "sma_crossover",
      params: { fast_period: 10, slow_period: 50 },
      instrument: "BTC-USD",
      source: "demo",
      interval: "1d",
      start_date: "2024-01-01",
      end_date: "2025-12-31",
      starting_capital: "10000",
      allocation_pct: "100",
      fee_bps: "10",
      slippage_bps: "5",
    });
  });
});
