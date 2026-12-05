import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { BacktestResults } from "@/components/backtests/backtest-results";
import { backtest, me, tradesPage } from "@/test/fixtures";
import { mockApi, renderWithClient } from "@/test/utils";

// Canvas/SVG chart libraries are exercised in the browser (Playwright); here they are stubbed.
vi.mock("@/components/charts/lazy", () => {
  const Stub = ({ name }: { name: string }) => <div data-testid={`chart-${name}`} />;
  return {
    LazyPriceChart: (props: { markers?: unknown[] }) => <div data-testid="chart-price">{props.markers?.length ?? 0} markers</div>,
    LazyEquityChart: () => <Stub name="equity" />,
    LazyDrawdownChart: () => <Stub name="drawdown" />,
    LazyReturnsChart: () => <Stub name="returns" />,
    LazyTradeDistributionChart: () => <Stub name="distribution" />,
  };
});

const ID = "22222222-2222-2222-2222-222222222222";
const chart = {
  candles: [{ time: 1704067200, open: 1, high: 2, low: 0.5, close: 1.5, volume: 10 }],
  indicators: {},
  indicator_specs: [],
  markers: [
    { time: 1704067200, fill_id: "f1", side: "buy", price: "100", quantity: "1", filled_at: "2024-01-01T00:00:00Z" },
    { time: 1704153600, fill_id: "f2", side: "sell", price: "110", quantity: "1", filled_at: "2024-01-02T00:00:00Z" },
  ],
  signals: [],
  params: { fast_period: 20, slow_period: 50 },
  data_changed: false,
  dataset: null,
};

function routes(detail = backtest()) {
  return mockApi([
    { match: new RegExp(`/backtests/${ID}$`), body: detail },
    { match: /\/auth\/me$/, body: me },
    { match: /\/chart$/, body: chart },
    { match: /\/equity/, body: { starting_capital: "10000", total_points: 0, points: [] } },
    { match: /\/trades/, body: tradesPage() },
    { match: /\/fills/, body: { items: [], page: 1, page_size: 20, total: 0, pages: 1 } },
    { match: /\/orders/, body: { items: [], page: 1, page_size: 20, total: 0, pages: 1 } },
    { match: /\/events/, body: { items: [], page: 1, page_size: 25, total: 0, pages: 1 } },
  ]);
}

describe("BacktestResults", () => {
  it("renders backend-computed metrics, chart markers and exports for a completed run", async () => {
    routes();
    renderWithClient(<BacktestResults id={ID} />);
    expect(await screen.findByText("MA test run")).toBeInTheDocument();
    expect(screen.getByText("+$2,345.67")).toBeInTheDocument();
    expect(screen.getAllByText("+23.46%").length).toBeGreaterThan(0);
    expect(screen.getByText("75.00%")).toBeInTheDocument();
    expect(screen.getByText("12.35%")).toBeInTheDocument();
    expect(screen.getByText("DEMO DATA")).toBeInTheDocument();
    expect(await screen.findByTestId("chart-price")).toHaveTextContent("2 markers");
    expect(screen.getByTestId("marker-count")).toHaveTextContent("2 execution markers");

    await userEvent.setup().click(screen.getByRole("button", { name: "Export" }));
    const exportLink = await screen.findByRole("menuitem", { name: /Trade history \(fills\)/ });
    expect(exportLink).toHaveAttribute("href", `/api/v1/backtests/${ID}/export/trades.csv`);
  });

  it("shows the trades tab from the API", async () => {
    routes();
    renderWithClient(<BacktestResults id={ID} />);
    await userEvent.setup().click(await screen.findByRole("tab", { name: /Trades/ }));
    expect(await screen.findByText("-$521.00")).toBeInTheDocument();
  });

  it("explains failures and offers a retry path", async () => {
    routes(backtest({ status: "failed", metrics: null, error_message: "coinbase: rate limit exceeded (HTTP 429)" }));
    renderWithClient(<BacktestResults id={ID} />);
    expect(await screen.findByText("The backtest failed")).toBeInTheDocument();
    expect(screen.getByText("coinbase: rate limit exceeded (HTTP 429)")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Adjust and run again/ })).toHaveAttribute(
      "href",
      "/backtests/new?strategy=sma_crossover&instrument=BTC-USD&source=demo&interval=1d",
    );
  });

  it("shows progress while queued", async () => {
    routes(backtest({ status: "queued", metrics: null, progress_message: "Queued" }));
    renderWithClient(<BacktestResults id={ID} />);
    expect(await screen.findByText("Waiting for a worker…")).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Backtest progress" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Cancel/ })).toBeInTheDocument();
  });

  it("shows a not-found error for another user's run", async () => {
    mockApi([{ match: /\/backtests\//, status: 404, body: { error: { code: "not_found", message: "Backtest not found" } } }]);
    renderWithClient(<BacktestResults id={ID} />);
    expect(await screen.findByText("Backtest not available")).toBeInTheDocument();
    expect(screen.getByText("Backtest not found")).toBeInTheDocument();
  });
});
