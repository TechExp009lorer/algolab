"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { LazyReturnsChart } from "@/components/charts/lazy";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/states";
import { Money, Pct } from "@/components/common/values";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatNumber, formatPct, formatWindow } from "@/lib/format";
import { useCompare } from "@/lib/queries";
import type { CompareItem, Metrics } from "@/lib/types";

type Row = { label: string; render: (m: Metrics) => React.ReactNode; best?: (values: number[]) => number };

const ROWS: Row[] = [
  { label: "Return", render: (m) => <Pct value={m.return_pct} />, best: (v) => Math.max(...v) },
  { label: "Net P&L", render: (m) => <Money value={m.net_pnl} signed colored /> },
  { label: "Buy & hold return", render: (m) => <Pct value={m.benchmark_return_pct} /> },
  { label: "Excess vs buy & hold", render: (m) => <Pct value={m.excess_return_pct} /> },
  { label: "Max drawdown", render: (m) => formatPct(m.max_drawdown_pct, { sign: false }) },
  { label: "Sharpe ratio", render: (m) => (m.sharpe_ratio === null ? "n/a" : formatNumber(m.sharpe_ratio, 2)) },
  { label: "Win rate", render: (m) => (m.win_rate_pct === null ? "n/a" : formatPct(m.win_rate_pct, { sign: false })) },
  {
    label: "Profit factor",
    render: (m) => (m.profit_factor !== null ? formatNumber(m.profit_factor, 2) : m.profit_factor_status === "no_losing_trades" ? "∞" : "n/a"),
  },
  { label: "Closed trades", render: (m) => m.closed_trades },
  { label: "Exposure", render: (m) => formatPct(m.exposure_pct, { sign: false }) },
  { label: "Fees + slippage", render: (m) => <Money value={Number(m.total_fees) + Number(m.total_slippage)} /> },
];

export function CompareView() {
  const params = useSearchParams();
  const ids = params.getAll("ids");
  const query = useCompare(ids);
  if (ids.length < 2) {
    return (
      <EmptyState
        title="Select at least two backtests"
        description="Choose completed backtests on the Backtests page and press Compare."
        action={
          <Button asChild>
            <Link href="/backtests">Go to backtests</Link>
          </Button>
        }
      />
    );
  }
  if (query.isPending) return <LoadingState label="Loading comparison…" />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  const items: CompareItem[] = query.data;

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Cumulative return</CardTitle>
          <CardDescription>Each run normalized to its own starting capital.</CardDescription>
        </CardHeader>
        <CardContent>
          <LazyReturnsChart
            series={items.map((it, i) => ({
              key: `run${i}`,
              name: it.backtest.name,
              data: it.curve.map((p) => ({ time: p.time, value: p.strategy_return_pct })),
            }))}
            height={340}
          />
        </CardContent>
      </Card>
      <Card className="py-0">
        <CardContent className="overflow-x-auto p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="min-w-40">Metric</TableHead>
                {items.map((it) => (
                  <TableHead key={it.backtest.id} className="min-w-48">
                    <Link href={`/backtests/${it.backtest.id}`} className="font-medium text-foreground hover:underline">
                      {it.backtest.name}
                    </Link>
                    <p className="text-xs font-normal text-muted-foreground">
                      {it.backtest.instrument} · {it.backtest.interval} · {formatWindow(it.backtest.start_at, it.backtest.end_at)}
                    </p>
                  </TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell className="text-muted-foreground">Parameters</TableCell>
                {items.map((it) => (
                  <TableCell key={it.backtest.id} className="text-xs">
                    {Object.entries(it.backtest.params)
                      .map(([k, v]) => `${k}=${v}`)
                      .join(", ")}
                  </TableCell>
                ))}
              </TableRow>
              {ROWS.map((row) => (
                <TableRow key={row.label}>
                  <TableCell className="text-muted-foreground">{row.label}</TableCell>
                  {items.map((it) => (
                    <TableCell key={it.backtest.id} className="num">
                      {it.backtest.metrics ? row.render(it.backtest.metrics) : "—"}
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
