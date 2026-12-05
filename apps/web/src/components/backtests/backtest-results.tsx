"use client";

import { Download, FlaskConical, Loader2, RotateCcw, Trash2, XCircle } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { BenchmarkCard, MetricsGrid } from "@/components/backtests/metrics-panel";
import {
  LazyDrawdownChart,
  LazyEquityChart,
  LazyPriceChart,
  LazyReturnsChart,
  LazyTradeDistributionChart,
} from "@/components/charts/lazy";
import { PageHeader } from "@/components/common/page-header";
import { type SortState } from "@/components/common/sort-header";
import { ErrorState, LoadingState } from "@/components/common/states";
import { StatusBadge } from "@/components/common/status-badge";
import { Money, Pct } from "@/components/common/values";
import { EventsList, FillsTable, OrdersTable, TradesTable } from "@/components/simulation/record-tables";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { buildUrl, errorMessage } from "@/lib/api";
import { formatDateTime, formatPrice, formatQty, formatWindow, titleCase } from "@/lib/format";
import {
  useBacktest,
  useBacktestChart,
  useBacktestEquity,
  useBacktestEvents,
  useBacktestFills,
  useBacktestOrders,
  useBacktestTrades,
  useCancelBacktest,
  useDeleteBacktest,
  useMe,
} from "@/lib/queries";
import type { BacktestDetail } from "@/lib/types";

const EXPORTS = [
  { kind: "trades.csv", label: "Trade history (fills) — CSV" },
  { kind: "round-trips.csv", label: "Round-trip trades — CSV" },
  { kind: "equity.csv", label: "Equity curve — CSV" },
  { kind: "metrics.csv", label: "Metrics — CSV" },
  { kind: "summary.json", label: "Settings & summary — JSON" },
];

export function BacktestResults({ id }: { id: string }) {
  const query = useBacktest(id);
  const me = useMe();
  const tz = me.data?.settings.display_timezone;

  if (query.isPending) return <LoadingState label="Loading backtest…" />;
  if (query.isError) return <ErrorState error={query.error} title="Backtest not available" onRetry={() => void query.refetch()} />;
  const run = query.data;
  const completed = run.status === "completed";

  return (
    <div className="space-y-6">
      <ResultsHeader run={run} />
      {run.status === "queued" || run.status === "running" ? <RunningCard run={run} /> : null}
      {run.status === "failed" ? (
        <Alert variant="destructive">
          <XCircle />
          <AlertTitle>The backtest failed</AlertTitle>
          <AlertDescription>
            <p>{run.error_message ?? "Unknown error"}</p>
            <Button asChild variant="outline" size="sm" className="mt-2">
              <Link href={rerunHref(run)}>
                <RotateCcw /> Adjust and run again
              </Link>
            </Button>
          </AlertDescription>
        </Alert>
      ) : null}
      {run.status === "cancelled" ? (
        <Alert>
          <AlertTitle>Cancelled</AlertTitle>
          <AlertDescription>This backtest was cancelled before completion.</AlertDescription>
        </Alert>
      ) : null}
      {completed && run.metrics ? <CompletedView run={run} timeZone={tz} /> : null}
    </div>
  );
}

function rerunHref(run: BacktestDetail): string {
  const q = new URLSearchParams({ strategy: run.strategy_id, instrument: run.instrument, source: run.source_id, interval: run.interval });
  return `/backtests/new?${q.toString()}`;
}

function ResultsHeader({ run }: { run: BacktestDetail }) {
  const router = useRouter();
  const cancel = useCancelBacktest();
  const remove = useDeleteBacktest();
  const active = run.status === "queued" || run.status === "running";
  return (
    <PageHeader
      title={
        <span className="flex flex-wrap items-center gap-2">
          {run.name}
          <StatusBadge status={run.status} />
          {run.is_demo_data ? (
            <Badge variant="outline" className="border-warning/50 text-warning">
              DEMO DATA
            </Badge>
          ) : null}
        </span>
      }
      description={`${run.strategy_name} · ${run.instrument} · ${run.interval} · ${formatWindow(run.start_at, run.end_at)} · ${titleCase(run.source_id)}`}
      actions={
        <>
          {run.status === "completed" ? (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline">
                  <Download /> Export
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-64">
                <DropdownMenuLabel>Download saved results</DropdownMenuLabel>
                <DropdownMenuSeparator />
                {EXPORTS.map((e) => (
                  <DropdownMenuItem key={e.kind} asChild>
                    <a href={buildUrl(`/backtests/${run.id}/export/${e.kind}`)} download data-testid={`export-${e.kind}`}>
                      {e.label}
                    </a>
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
          ) : null}
          <Button asChild variant="outline">
            <Link href={rerunHref(run)}>
              <FlaskConical /> New run
            </Link>
          </Button>
          {active ? (
            <Button
              variant="destructive"
              disabled={cancel.isPending}
              onClick={() => cancel.mutate(run.id, { onError: (e) => toast.error(errorMessage(e)) })}
            >
              <XCircle /> Cancel
            </Button>
          ) : (
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button variant="ghost" size="icon" aria-label="Delete backtest">
                  <Trash2 />
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Delete this backtest?</AlertDialogTitle>
                  <AlertDialogDescription>
                    Its orders, fills, trades, equity history and metrics are permanently removed.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Keep</AlertDialogCancel>
                  <AlertDialogAction
                    onClick={() =>
                      remove.mutate(run.id, {
                        onSuccess: () => {
                          toast.success("Backtest deleted");
                          router.push("/backtests");
                        },
                        onError: (e) => toast.error(errorMessage(e)),
                      })
                    }
                  >
                    Delete
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          )}
        </>
      }
    />
  );
}

function RunningCard({ run }: { run: BacktestDetail }) {
  return (
    <Card>
      <CardContent className="flex items-center gap-4 py-6">
        <Loader2 className="size-6 animate-spin text-primary" aria-hidden="true" />
        <div className="flex-1 space-y-2">
          <p className="font-medium">{run.status === "queued" ? "Waiting for a worker…" : "Simulating…"}</p>
          <p className="text-sm text-muted-foreground">{run.progress_message}</p>
          <Progress value={run.status === "queued" ? 15 : 60} aria-label="Backtest progress" />
        </div>
      </CardContent>
    </Card>
  );
}

function CompletedView({ run, timeZone }: { run: BacktestDetail; timeZone?: string }) {
  const m = run.metrics!;
  const chart = useBacktestChart(run.id, true);
  const equity = useBacktestEquity(run.id, true);
  const [showSignals, setShowSignals] = useState(false);
  const [tradeSort, setTradeSort] = useState<SortState>({ sort: "seq", order: "asc" });
  const [tradePage, setTradePage] = useState(1);
  const [fillPage, setFillPage] = useState(1);
  const [orderPage, setOrderPage] = useState(1);
  const [eventPage, setEventPage] = useState(1);
  const trades = useBacktestTrades(run.id, { page: tradePage, page_size: 20, sort: tradeSort.sort, order: tradeSort.order }, true);
  const allTrades = useBacktestTrades(run.id, { page: 1, page_size: 200 }, true);
  const fills = useBacktestFills(run.id, { page: fillPage, page_size: 20 }, true);
  const orders = useBacktestOrders(run.id, { page: orderPage, page_size: 20 }, true);
  const events = useBacktestEvents(run.id, { page: eventPage, page_size: 25 }, true);
  const rsi = run.strategy_id === "rsi_reversion" ? { oversold: run.params.oversold, overbought: run.params.overbought } : undefined;

  return (
    <>
      <MetricsGrid m={m} />
      {run.position && Number(run.position.quantity) > 0 ? (
        <Alert className="border-warning/40">
          <AlertTitle>Position still open at the end of the test</AlertTitle>
          <AlertDescription>
            {formatQty(run.position.quantity)} {run.instrument} bought at an average {formatPrice(run.position.average_cost)}, valued at the last close{" "}
            {formatPrice(run.position.mark_price)} — unrealized <Money value={run.position.unrealized_pnl} signed colored /> (
            <Pct value={run.position.unrealized_pct} />). It is included in ending equity but not counted as a closed trade.
          </AlertDescription>
        </Alert>
      ) : null}

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <CardTitle>Price, indicators &amp; executions</CardTitle>
            <CardDescription>
              Arrows mark actual simulated fills (▲ buy below the bar, ▼ sell above), placed on the candle whose open they executed at.
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            <Switch id="show-signals" checked={showSignals} onCheckedChange={setShowSignals} />
            <Label htmlFor="show-signals" className="text-sm">
              Show signals
            </Label>
          </div>
        </CardHeader>
        <CardContent>
          {chart.isPending ? (
            <LoadingState label="Loading chart…" />
          ) : chart.isError ? (
            <ErrorState error={chart.error} onRetry={() => void chart.refetch()} />
          ) : (
            <>
              {chart.data.data_changed ? (
                <Alert className="mb-3">
                  <AlertDescription>
                    The cached market data changed since this run (fingerprint mismatch); the chart may differ slightly from the data used.
                  </AlertDescription>
                </Alert>
              ) : null}
              <LazyPriceChart
                candles={chart.data.candles}
                indicators={chart.data.indicators}
                specs={chart.data.indicator_specs}
                markers={chart.data.markers}
                signals={chart.data.signals}
                showSignals={showSignals}
                rsiLevels={rsi}
                height={chart.data.indicator_specs.some((s) => s.pane !== "price") ? 560 : 460}
              />
              <p className="mt-2 text-xs text-muted-foreground" data-testid="marker-count">
                {chart.data.markers.length} execution markers · {chart.data.signals.length} signals · {chart.data.candles.length} candles
              </p>
            </>
          )}
        </CardContent>
      </Card>

      <Tabs defaultValue="performance" className="space-y-4">
        <TabsList className="flex-wrap">
          <TabsTrigger value="performance">Performance</TabsTrigger>
          <TabsTrigger value="trades">Trades ({m.closed_trades})</TabsTrigger>
          <TabsTrigger value="fills">Fills ({m.fills_total})</TabsTrigger>
          <TabsTrigger value="orders">Orders ({m.orders_total})</TabsTrigger>
          <TabsTrigger value="events">Event log</TabsTrigger>
          <TabsTrigger value="settings">Settings &amp; data</TabsTrigger>
        </TabsList>

        <TabsContent value="performance" className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle className="text-base">Equity curve</CardTitle>
              <CardDescription>Portfolio value at each candle close vs. the buy-and-hold benchmark.</CardDescription>
            </CardHeader>
            <CardContent>
              {equity.data ? <LazyEquityChart points={equity.data.points} /> : <LoadingState />}
            </CardContent>
          </Card>
          <BenchmarkCard m={m} />
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle className="text-base">Drawdown</CardTitle>
              <CardDescription>Decline from the running equity peak (max {Number(m.max_drawdown_pct).toFixed(2)}%).</CardDescription>
            </CardHeader>
            <CardContent>{equity.data ? <LazyDrawdownChart points={equity.data.points} /> : <LoadingState />}</CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Trade outcomes</CardTitle>
              <CardDescription>Distribution of closed-trade returns.</CardDescription>
            </CardHeader>
            <CardContent>
              {allTrades.data?.items.length ? (
                <LazyTradeDistributionChart trades={allTrades.data.items} />
              ) : (
                <p className="py-10 text-center text-sm text-muted-foreground">No closed trades</p>
              )}
            </CardContent>
          </Card>
          <Card className="lg:col-span-3">
            <CardHeader>
              <CardTitle className="text-base">Cumulative return: strategy vs buy &amp; hold</CardTitle>
            </CardHeader>
            <CardContent>
              {equity.data ? (
                <LazyReturnsChart
                  series={[
                    {
                      key: "strategy",
                      name: "Strategy",
                      data: equity.data.points.map((p) => ({ time: p.time, value: (p.equity / Number(m.starting_capital) - 1) * 100 })),
                    },
                    {
                      key: "benchmark",
                      name: "Buy & hold",
                      dashed: true,
                      data: equity.data.points.map((p) => ({
                        time: p.time,
                        value: p.benchmark === null ? null : (p.benchmark / Number(m.starting_capital) - 1) * 100,
                      })),
                    },
                  ]}
                />
              ) : (
                <LoadingState />
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="trades">
          <TradesTable
            query={trades}
            sort={tradeSort}
            onSort={(s) => {
              setTradeSort(s);
              setTradePage(1);
            }}
            onPage={setTradePage}
            timeZone={timeZone}
          />
        </TabsContent>
        <TabsContent value="fills">
          <FillsTable query={fills} onPage={setFillPage} timeZone={timeZone} />
        </TabsContent>
        <TabsContent value="orders">
          <OrdersTable query={orders} onPage={setOrderPage} timeZone={timeZone} />
        </TabsContent>
        <TabsContent value="events">
          <EventsList query={events} onPage={setEventPage} timeZone={timeZone} />
        </TabsContent>
        <TabsContent value="settings">
          <RunSettings run={run} timeZone={timeZone} />
        </TabsContent>
      </Tabs>
    </>
  );
}

function RunSettings({ run, timeZone }: { run: BacktestDetail; timeZone?: string }) {
  const quality = run.data_quality as { gap_count?: number; total_missing_candles?: number } | null;
  const rows: [string, React.ReactNode][] = [
    ["Strategy", `${run.strategy_name} (v${run.strategy_version})`],
    ["Parameters", Object.entries(run.params).map(([k, v]) => `${k}=${v}`).join(", ")],
    ["Instrument", `${run.instrument} (${run.asset_class})`],
    ["Interval", run.interval],
    ["Window (UTC)", formatWindow(run.start_at, run.end_at)],
    ["Starting capital", <Money key="cap" value={run.starting_capital} />],
    ["Allocation per buy", `${Number(run.allocation_pct)}% of cash`],
    ["Fees / slippage", `${Number(run.fee_bps)} bps / ${Number(run.slippage_bps)} bps`],
    ["Risk-free rate (Sharpe)", `${Number(run.risk_free_rate) * 100}% per year`],
    ["Data source", `${titleCase(run.source_id)}${run.dataset ? ` — ${run.dataset.label}` : ""}`],
    ["Candles used", `${run.candles_used?.toLocaleString()} (${run.warmup_candles} warm-up + ${run.window_candles} in window)`],
    ["Data gaps", quality ? `${quality.gap_count ?? 0} gaps, ${quality.total_missing_candles ?? 0} missing candles (never filled)` : "—"],
    ["Data fingerprint (SHA-256)", <code key="fp" className="text-xs break-all">{run.data_fingerprint}</code>],
    ["Engine version", run.engine_version],
    ["Submitted / completed", `${formatDateTime(run.created_at, timeZone)} / ${formatDateTime(run.completed_at, timeZone)}`],
  ];
  return (
    <Card>
      <CardContent className="pt-6">
        <dl className="grid gap-x-6 gap-y-3 text-sm md:grid-cols-2">
          {rows.map(([label, value]) => (
            <div key={label} className="space-y-0.5">
              <dt className="text-xs text-muted-foreground">{label}</dt>
              <dd className="num">{value}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-4 text-xs text-muted-foreground">
          Re-running with identical settings on the same dataset reproduces identical results (same fingerprint, deterministic engine).
        </p>
      </CardContent>
    </Card>
  );
}
