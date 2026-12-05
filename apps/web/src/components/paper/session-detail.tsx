"use client";

import {
  Activity,
  Banknote,
  CircleDollarSign,
  Coins,
  Loader2,
  Pause,
  Play,
  Receipt,
  Square,
  TrendingUp,
  Trophy,
  Wifi,
  WifiOff,
} from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { LazyEquityChart, LazyPriceChart } from "@/components/charts/lazy";
import { PageHeader } from "@/components/common/page-header";
import { StatCard } from "@/components/common/stat-card";
import { ErrorState, LoadingState } from "@/components/common/states";
import { StatusBadge } from "@/components/common/status-badge";
import { Money, Pct, Side } from "@/components/common/values";
import { EventsList, FillsTable, OrdersTable, TradesTable } from "@/components/simulation/record-tables";
import { type SortState } from "@/components/common/sort-header";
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { errorMessage } from "@/lib/api";
import { formatDateTime, formatPct, formatPrice, formatQty, formatRelative, titleCase } from "@/lib/format";
import { useMe, usePaperSession, useSessionAction, useSessionPart } from "@/lib/queries";
import type { ChartData, EquitySeries, Fill, Order, Page, PaperSessionDetail, SimEvent, Trade } from "@/lib/types";
import { useSessionStream } from "@/lib/use-session-stream";

const LIVE = new Set(["initializing", "running"]);

export function SessionDetail({ id }: { id: string }) {
  const query = usePaperSession(id);
  const me = useMe();
  const tz = me.data?.settings.display_timezone;
  const live = query.data ? LIVE.has(query.data.status) || (query.data.status === "stopped" && !query.data.capital_released_at) : false;
  const stream = useSessionStream(id, live);

  if (query.isPending) return <LoadingState label="Loading session…" />;
  if (query.isError) return <ErrorState error={query.error} title="Session not available" onRetry={() => void query.refetch()} />;
  const s = query.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-2">
            {s.name}
            <StatusBadge status={s.status} />
            {s.is_synthetic_feed ? (
              <Badge variant="outline" className="border-warning/50 text-warning">
                SIMULATED FEED
              </Badge>
            ) : null}
          </span>
        }
        description={`${s.strategy_name} · ${s.instrument} · ${s.interval} candles · ${s.source_name}`}
        actions={<SessionControls session={s} />}
      />
      <Alert className="border-info/30 bg-info/5">
        <Activity className="text-info" />
        <AlertTitle className="flex flex-wrap items-center gap-2">
          Data <StatusBadge status={s.data_status} />
          <span className="flex items-center gap-1 text-xs font-normal text-muted-foreground">
            {stream === "live" ? <Wifi className="size-3.5 text-positive" /> : <WifiOff className="size-3.5" />}
            {stream === "live" ? "live updates" : stream === "connecting" ? "connecting…" : "polling"}
          </span>
        </AlertTitle>
        <AlertDescription className="space-y-1">
          <p>{s.data_status_detail ?? "Waiting for the first tick."}</p>
          <p className="text-xs">
            Last completed candle {s.last_processed_candle_ts ? formatDateTime(s.last_processed_candle_ts, tz) : "—"} · last worker tick{" "}
            {formatRelative(s.last_tick_at)} · last quote {s.last_quote_price ? formatPrice(s.last_quote_price) : "—"}
            {s.last_quote_at ? ` at ${formatDateTime(s.last_quote_at, tz)}` : ""}
          </p>
          <p className="text-xs text-muted-foreground">{s.feed_notice}</p>
        </AlertDescription>
      </Alert>
      {s.error_message ? (
        <Alert variant="destructive">
          <AlertTitle>Session halted</AlertTitle>
          <AlertDescription>{s.error_message} — fix the cause (e.g. credentials) and press Resume, or stop the session.</AlertDescription>
        </Alert>
      ) : null}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatCard label="Equity" icon={Coins} value={<Money value={s.account.equity} />} hint={<Pct value={s.account.return_pct} />} />
        <StatCard label="Net P&L" icon={TrendingUp} value={<Money value={s.account.net_pnl} signed colored />} hint={`from ${Number(s.account.starting_capital).toLocaleString("en-US", { style: "currency", currency: "USD" })}`} />
        <StatCard label="Cash" icon={Banknote} value={<Money value={s.account.cash} />} hint={s.account.capital_released ? "released to main account" : "available in session"} />
        <StatCard label="Position value" icon={Activity} value={<Money value={s.account.position_value} />} hint={s.position ? `${formatQty(s.position.quantity)} ${s.instrument}` : "flat"} />
        <StatCard label="Realized P&L" icon={CircleDollarSign} value={<Money value={s.account.realized_pnl} signed colored />} />
        <StatCard label="Unrealized P&L" icon={TrendingUp} value={<Money value={s.account.unrealized_pnl} signed colored />} />
        <StatCard label="Fees paid" icon={Receipt} value={<Money value={s.account.fees_paid} />} hint={`${Number(s.fee_bps)} bps fee · ${Number(s.slippage_bps)} bps slippage`} />
        <StatCard
          label="Win rate"
          icon={Trophy}
          value={s.stats.win_rate_pct === null ? "n/a" : formatPct(s.stats.win_rate_pct, { sign: false })}
          hint={`${s.stats.closed_trades} closed · ${s.stats.fills_total} fills · ${s.stats.orders_total} orders`}
        />
      </div>

      {s.position || s.pending_order ? (
        <div className="grid gap-4 md:grid-cols-2">
          {s.position ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Open position</CardTitle>
              </CardHeader>
              <CardContent className="num grid grid-cols-2 gap-2 text-sm">
                <span className="text-muted-foreground">Quantity</span>
                <span>{formatQty(s.position.quantity)}</span>
                <span className="text-muted-foreground">Average cost</span>
                <span>{formatPrice(s.position.average_cost)}</span>
                <span className="text-muted-foreground">Mark price</span>
                <span>{formatPrice(s.position.mark_price)}</span>
                <span className="text-muted-foreground">Unrealized</span>
                <span>
                  <Money value={s.position.unrealized_pnl} signed colored /> (<Pct value={s.position.unrealized_pct} />)
                </span>
              </CardContent>
            </Card>
          ) : null}
          {s.pending_order ? (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  Pending order <Side side={s.pending_order.side} />
                </CardTitle>
                <CardDescription>Fills at the first fresh market quote after the signal.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-1 text-sm">
                <p>{s.pending_order.description}</p>
                <p className="text-xs text-muted-foreground">Decided {formatDateTime(s.pending_order.decision_at, tz)}</p>
              </CardContent>
            </Card>
          ) : null}
        </div>
      ) : null}

      <LiveChart session={s} />
      <SessionRecords session={s} timeZone={tz} />
      <SessionInfo session={s} timeZone={tz} />
      <p className="text-xs text-muted-foreground">{s.disclaimer}</p>
    </div>
  );
}

function SessionControls({ session }: { session: PaperSessionDetail }) {
  const action = useSessionAction(session.id);
  const [pending, setPending] = useState<string | null>(null);
  const run = (a: "start" | "pause" | "resume" | "stop") => {
    setPending(a);
    action.mutate(a, {
      onSuccess: () => toast.success(`Session ${a === "stop" ? "stopped" : a === "start" ? "started" : `${a}d`}`),
      onError: (e) => toast.error(errorMessage(e)),
      onSettled: () => setPending(null),
    });
  };
  const busy = (a: string) => (pending === a ? <Loader2 className="animate-spin" /> : null);
  const s = session.status;
  return (
    <>
      {s === "created" ? (
        <Button onClick={() => run("start")} disabled={!!pending}>
          {busy("start") ?? <Play />} Start
        </Button>
      ) : null}
      {s === "running" || s === "initializing" ? (
        <Button variant="outline" onClick={() => run("pause")} disabled={!!pending}>
          {busy("pause") ?? <Pause />} Pause
        </Button>
      ) : null}
      {s === "paused" || s === "error" ? (
        <Button onClick={() => run("resume")} disabled={!!pending}>
          {busy("resume") ?? <Play />} Resume
        </Button>
      ) : null}
      {s !== "stopped" ? (
        <AlertDialog>
          <AlertDialogTrigger asChild>
            <Button variant="destructive" disabled={!!pending}>
              {busy("stop") ?? <Square />} Stop
            </Button>
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>Stop this session permanently?</AlertDialogTitle>
              <AlertDialogDescription>
                Pending orders are cancelled. An open position is sold at the next fresh market quote (simulated, with fees and slippage), then the
                session&apos;s virtual cash returns to your main account. A stopped session cannot be restarted.
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Keep running</AlertDialogCancel>
              <AlertDialogAction onClick={() => run("stop")}>Stop session</AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      ) : null}
    </>
  );
}

function LiveChart({ session }: { session: PaperSessionDetail }) {
  const chart = useSessionPart<ChartData>(session.id, "chart");
  const equity = useSessionPart<EquitySeries>(session.id, "equity");
  const rsi = session.strategy_id === "rsi_reversion" ? { oversold: session.params.oversold, overbought: session.params.overbought } : undefined;
  return (
    <div className="grid gap-4 xl:grid-cols-3">
      <Card className="xl:col-span-2">
        <CardHeader>
          <CardTitle>Live candles &amp; executions</CardTitle>
          <CardDescription>Completed {session.interval} candles from {session.source_name}; arrows are simulated fills.</CardDescription>
        </CardHeader>
        <CardContent>
          {chart.data ? (
            chart.data.candles.length ? (
              <LazyPriceChart
                candles={chart.data.candles}
                indicators={chart.data.indicators}
                specs={chart.data.indicator_specs}
                markers={chart.data.markers}
                signals={chart.data.signals}
                rsiLevels={rsi}
                height={chart.data.indicator_specs.some((x) => x.pane !== "price") ? 500 : 420}
              />
            ) : (
              <p className="py-16 text-center text-sm text-muted-foreground">Waiting for warm-up candles…</p>
            )
          ) : chart.isError ? (
            <ErrorState error={chart.error} />
          ) : (
            <LoadingState />
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Session equity</CardTitle>
          <CardDescription>Marked at each completed candle and fill.</CardDescription>
        </CardHeader>
        <CardContent>
          {equity.data && equity.data.points.length > 1 ? (
            <LazyEquityChart points={equity.data.points} height={260} />
          ) : (
            <p className="py-16 text-center text-sm text-muted-foreground">Equity history appears as candles are processed.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function SessionRecords({ session, timeZone }: { session: PaperSessionDetail; timeZone?: string }) {
  const [eventPage, setEventPage] = useState(1);
  const [orderPage, setOrderPage] = useState(1);
  const [fillPage, setFillPage] = useState(1);
  const [tradePage, setTradePage] = useState(1);
  const [sort, setSort] = useState<SortState>({ sort: "seq", order: "desc" });
  const events = useSessionPart<Page<SimEvent>>(session.id, "events", { page: eventPage, page_size: 20 });
  const orders = useSessionPart<Page<Order>>(session.id, "orders", { page: orderPage, page_size: 20 });
  const fills = useSessionPart<Page<Fill>>(session.id, "fills", { page: fillPage, page_size: 20 });
  const trades = useSessionPart<Page<Trade>>(session.id, "trades", { page: tradePage, page_size: 20, sort: sort.sort, order: sort.order });
  return (
    <Tabs defaultValue="events">
      <TabsList>
        <TabsTrigger value="events">Events</TabsTrigger>
        <TabsTrigger value="orders">Orders ({session.stats.orders_total})</TabsTrigger>
        <TabsTrigger value="fills">Fills ({session.stats.fills_total})</TabsTrigger>
        <TabsTrigger value="trades">Trades ({session.stats.closed_trades})</TabsTrigger>
      </TabsList>
      <TabsContent value="events">
        <EventsList query={events} onPage={setEventPage} timeZone={timeZone} />
      </TabsContent>
      <TabsContent value="orders">
        <OrdersTable query={orders} onPage={setOrderPage} timeZone={timeZone} />
      </TabsContent>
      <TabsContent value="fills">
        <FillsTable query={fills} onPage={setFillPage} timeZone={timeZone} />
      </TabsContent>
      <TabsContent value="trades">
        <TradesTable query={trades} sort={sort} onSort={setSort} onPage={setTradePage} timeZone={timeZone} />
      </TabsContent>
    </Tabs>
  );
}

function SessionInfo({ session: s, timeZone }: { session: PaperSessionDetail; timeZone?: string }) {
  const rows: [string, string][] = [
    ["Parameters", Object.entries(s.params).map(([k, v]) => `${k}=${v}`).join(", ")],
    ["Allocation per buy", `${Number(s.allocation_pct)}% of session cash`],
    ["Max quote age", `${s.max_quote_age_seconds}s (older quotes are never used for fills)`],
    ["Warm-up", s.warmup_candles ? `${s.warmup_candles} candles from ${formatDateTime(s.warmup_start_ts, timeZone)}` : "pending"],
    ["Created", formatDateTime(s.created_at, timeZone)],
    ["Started", formatDateTime(s.started_at, timeZone)],
    ["Paused / resumed", `${formatDateTime(s.paused_at, timeZone)} / ${formatDateTime(s.resumed_at, timeZone)}`],
    ["Stopped", formatDateTime(s.stopped_at, timeZone)],
    ["Capital released", formatDateTime(s.capital_released_at, timeZone)],
    ["Status", titleCase(s.status)],
  ];
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Session details</CardTitle>
      </CardHeader>
      <CardContent>
        <dl className="grid gap-x-6 gap-y-3 text-sm md:grid-cols-2 xl:grid-cols-3">
          {rows.map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs text-muted-foreground">{label}</dt>
              <dd className="num">{value}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}
