"use client";

import { ArrowDownRight, ArrowUpRight, Eye, FlaskConical, Radio, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { LazyPriceChart } from "@/components/charts/lazy";
import { ErrorState, LoadingState } from "@/components/common/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { errorMessage } from "@/lib/api";
import { useStrategies, useStrategyPreview } from "@/lib/queries";
import type { Strategy } from "@/lib/types";

export function StrategyExplorer() {
  const strategies = useStrategies();
  if (strategies.isPending) return <LoadingState label="Loading strategies…" />;
  if (strategies.isError) return <ErrorState error={strategies.error} onRetry={() => void strategies.refetch()} />;
  return (
    <div className="grid gap-6 xl:grid-cols-3">
      {strategies.data.map((s) => (
        <StrategyCard key={s.id} strategy={s} />
      ))}
    </div>
  );
}

function StrategyCard({ strategy }: { strategy: Strategy }) {
  const [previewOpen, setPreviewOpen] = useState(false);
  return (
    <Card className="flex flex-col" data-testid={`strategy-${strategy.id}`}>
      <CardHeader>
        <div className="flex items-start justify-between gap-2">
          <CardTitle className="text-lg">{strategy.name}</CardTitle>
          <Badge variant="outline">v{strategy.version}</Badge>
        </div>
        <CardDescription>{strategy.objective}</CardDescription>
      </CardHeader>
      <CardContent className="flex-1 space-y-5 text-sm">
        <section aria-label="Indicators used" className="flex flex-wrap gap-1.5">
          {strategy.indicators_used.map((i) => (
            <Badge key={i} variant="secondary">
              {i}
            </Badge>
          ))}
        </section>
        <section className="space-y-2">
          <div className="flex gap-2 rounded-lg border border-positive/25 bg-positive/5 p-3">
            <ArrowUpRight className="mt-0.5 size-4 shrink-0 text-positive" aria-hidden="true" />
            <p>
              <span className="font-semibold text-positive">Buy: </span>
              {strategy.buy_rule}
            </p>
          </div>
          <div className="flex gap-2 rounded-lg border border-negative/25 bg-negative/5 p-3">
            <ArrowDownRight className="mt-0.5 size-4 shrink-0 text-negative" aria-hidden="true" />
            <p>
              <span className="font-semibold text-negative">Sell: </span>
              {strategy.sell_rule}
            </p>
          </div>
        </section>
        <section className="space-y-2">
          <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">Parameters</h3>
          <div className="overflow-x-auto rounded-lg border">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Parameter</TableHead>
                  <TableHead className="text-right">Default</TableHead>
                  <TableHead className="text-right">Range</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {strategy.parameters.map((p) => (
                  <TableRow key={p.name}>
                    <TableCell>
                      <span className="font-medium">{p.label}</span>
                      {p.description ? <span className="block text-xs text-muted-foreground">{p.description}</span> : null}
                    </TableCell>
                    <TableCell className="num text-right">{p.default}</TableCell>
                    <TableCell className="num text-right text-muted-foreground">
                      {p.minimum}–{p.maximum}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
          {strategy.constraints.map((c) => (
            <p key={c.message} className="text-xs text-muted-foreground">
              {c.message}
            </p>
          ))}
          <p className="text-xs text-muted-foreground">
            Needs {strategy.warmup_bars_default} completed candles before the first possible signal (defaults); backtests load{" "}
            {strategy.history_bars_default} warm-up candles so indicators have converged.
          </p>
        </section>
        <section className="space-y-2">
          <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
            <ShieldAlert className="size-3.5 text-warning" aria-hidden="true" /> Risks &amp; limitations
          </h3>
          <ul className="list-disc space-y-1 pl-5 text-muted-foreground">
            {strategy.risks.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </section>
        {previewOpen ? <StrategyPreviewPanel strategy={strategy} /> : null}
      </CardContent>
      <CardFooter className="flex flex-wrap gap-2">
        <Button asChild>
          <Link href={`/backtests/new?strategy=${strategy.id}`}>
            <FlaskConical /> Backtest this strategy
          </Link>
        </Button>
        <Button asChild variant="outline">
          <Link href={`/paper?strategy=${strategy.id}`}>
            <Radio /> Paper trade
          </Link>
        </Button>
        <Button variant="ghost" onClick={() => setPreviewOpen((v) => !v)} aria-expanded={previewOpen}>
          <Eye /> {previewOpen ? "Hide preview" : "Preview signals"}
        </Button>
      </CardFooter>
    </Card>
  );
}

function StrategyPreviewPanel({ strategy }: { strategy: Strategy }) {
  const preview = useStrategyPreview();
  const { mutate } = preview;
  useEffect(() => {
    mutate({
      strategyId: strategy.id,
      body: { instrument: "BTC-USD", source: "demo", interval: "1d", start_date: "2024-01-01", end_date: "2024-12-31", params: {} },
    });
  }, [mutate, strategy.id]);
  return (
    <section className="space-y-2" aria-label="Signal preview">
      <p className="text-xs text-muted-foreground">
        Default parameters on BTC-USD daily <Badge variant="outline" className="border-warning/50 text-warning">DEMO DATA</Badge> for 2024 —
        signals only (no orders simulated).
      </p>
      {preview.isPending || !preview.data ? (
        preview.isError ? (
          <Alert variant="destructive">
            <AlertDescription>{errorMessage(preview.error)}</AlertDescription>
          </Alert>
        ) : (
          <LoadingState label="Computing indicators…" />
        )
      ) : (
        <>
          <LazyPriceChart
            candles={preview.data.candles}
            indicators={preview.data.indicators}
            specs={strategy.series}
            signals={preview.data.signals}
            showSignals
            rsiLevels={strategy.id === "rsi_reversion" ? { oversold: 30, overbought: 70 } : undefined}
            height={strategy.series.some((s) => s.pane !== "price") ? 420 : 320}
            ariaLabel={`${strategy.name} indicator preview`}
          />
          <p className="text-xs text-muted-foreground">{preview.data.signals.length} signals in the window (yellow dots).</p>
        </>
      )}
    </section>
  );
}
