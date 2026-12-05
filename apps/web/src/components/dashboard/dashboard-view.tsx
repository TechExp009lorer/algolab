"use client";

import {
  Activity,
  ArrowRight,
  Banknote,
  CircleDollarSign,
  FlaskConical,
  Lightbulb,
  Percent,
  Radio,
  Receipt,
  TrendingUp,
  Trophy,
  Wallet,
} from "lucide-react";
import Link from "next/link";

import { LazyAllocationChart, LazyValueChart } from "@/components/charts/lazy";
import { DisclaimerBanner } from "@/components/common/disclaimer";
import { PageHeader } from "@/components/common/page-header";
import { StatCard } from "@/components/common/stat-card";
import { EmptyState, ErrorState } from "@/components/common/states";
import { StatusBadge } from "@/components/common/status-badge";
import { Money, Pct } from "@/components/common/values";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatPct, formatRelative } from "@/lib/format";
import { useDashboard, useMe } from "@/lib/queries";

export function DashboardView() {
  const me = useMe();
  const query = useDashboard();
  const name = me.data?.user.display_name ?? "";

  return (
    <div className="space-y-6">
      <PageHeader
        title={name ? `Welcome back, ${name}` : "Dashboard"}
        description="Your virtual portfolio, live paper-trading sessions and recent simulations."
        actions={
          <>
            <Button asChild variant="outline">
              <Link href="/paper">
                <Radio /> Start paper trading
              </Link>
            </Button>
            <Button asChild>
              <Link href="/backtests/new">
                <FlaskConical /> New backtest
              </Link>
            </Button>
          </>
        }
      />
      <DisclaimerBanner />
      {query.isError ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : null}
      <Kpis />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Portfolio value</CardTitle>
            <CardDescription>Main virtual account plus capital held in live sessions (snapshots every few minutes).</CardDescription>
          </CardHeader>
          <CardContent>
            {query.data ? (
              query.data.equity_curve.length > 1 ? (
                <LazyValueChart points={query.data.equity_curve} />
              ) : (
                <EmptyState
                  title="Not enough history yet"
                  description="The curve fills in as paper-trading sessions run. Backtests have their own equity curves."
                  className="h-[260px] justify-center"
                />
              )
            ) : (
              <Skeleton className="h-[260px] w-full" />
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Allocation</CardTitle>
            <CardDescription>Cash vs. positions in live sessions</CardDescription>
          </CardHeader>
          <CardContent>
            {query.data ? (
              <LazyAllocationChart slices={query.data.portfolio.allocation.map((a) => ({ label: a.label, value: Number(a.value) }))} />
            ) : (
              <Skeleton className="h-[220px] w-full" />
            )}
          </CardContent>
        </Card>
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <RecentBacktests />
        <RecentSessions />
        <QuickActions />
      </div>
    </div>
  );
}

function Kpis() {
  const query = useDashboard();
  const p = query.data?.portfolio;
  const loading = query.isPending;
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-4" aria-label="Portfolio summary">
      <StatCard loading={loading} label="Portfolio value" icon={Wallet} value={<Money value={p?.total_value} />} hint={p ? `started at ${Number(p.starting_balance).toLocaleString("en-US", { style: "currency", currency: "USD" })}` : undefined} />
      <StatCard loading={loading} label="Available cash" icon={Banknote} value={<Money value={p?.available_cash} />} hint={p ? <span>reserved in sessions <Money value={p.reserved_in_sessions} /></span> : undefined} />
      <StatCard loading={loading} label="Total return" icon={Percent} value={<Pct value={p?.return_pct} />} hint={p ? <Money value={p.net_pnl} signed colored /> : undefined} />
      <StatCard loading={loading} label="Realized P&L" icon={CircleDollarSign} value={<Money value={p?.realized_pnl} signed colored />} hint="closed positions, net of costs" />
      <StatCard loading={loading} label="Unrealized P&L" icon={TrendingUp} value={<Money value={p?.unrealized_pnl} signed colored />} hint={p ? `${p.open_positions} open position(s)` : undefined} />
      <StatCard loading={loading} label="Completed trades" icon={Receipt} value={p?.completed_trades ?? "—"} hint="paper-trading round trips" />
      <StatCard loading={loading} label="Win rate" icon={Trophy} value={p?.win_rate_pct === null || p === undefined ? "n/a" : formatPct(p.win_rate_pct, { sign: false })} hint={p ? `${p.winning_trades} winning` : undefined} />
      <StatCard loading={loading} label="Active sessions" icon={Activity} value={p?.active_sessions ?? "—"} hint={<Link href="/paper" className="hover:underline">manage sessions</Link>} />
    </div>
  );
}

function RecentBacktests() {
  const query = useDashboard();
  const stats = query.data?.backtests;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Recent backtests</CardTitle>
        <CardDescription>
          {stats ? `${stats.completed} completed · avg return ${stats.average_return_pct === null ? "n/a" : formatPct(stats.average_return_pct)}` : " "}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        {query.data?.recent_backtests.length === 0 ? (
          <EmptyState title="No backtests yet" action={<Button asChild size="sm"><Link href="/backtests/new">Run one</Link></Button>} />
        ) : null}
        {query.data?.recent_backtests.map((b) => (
          <Link key={b.id} href={`/backtests/${b.id}`} className="flex items-center justify-between gap-3 rounded-lg border p-3 text-sm transition-colors hover:bg-muted/50">
            <div className="min-w-0">
              <p className="truncate font-medium">{b.name}</p>
              <p className="text-xs text-muted-foreground">{formatRelative(b.created_at)}</p>
            </div>
            {b.status === "completed" ? <Pct value={b.return_pct} className="font-medium" /> : <StatusBadge status={b.status} />}
          </Link>
        ))}
        {query.isPending ? <Skeleton className="h-32 w-full" /> : null}
        <Button asChild variant="link" className="px-0">
          <Link href="/backtests">
            All backtests <ArrowRight />
          </Link>
        </Button>
      </CardContent>
    </Card>
  );
}

function RecentSessions() {
  const query = useDashboard();
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Paper-trading sessions</CardTitle>
        <CardDescription>Live forward tests with virtual money</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        {query.data?.recent_sessions.length === 0 ? (
          <EmptyState title="No sessions yet" action={<Button asChild size="sm"><Link href="/paper">Create one</Link></Button>} />
        ) : null}
        {query.data?.recent_sessions.map((s) => (
          <Link key={s.id} href={`/paper/${s.id}`} className="flex items-center justify-between gap-3 rounded-lg border p-3 text-sm transition-colors hover:bg-muted/50">
            <div className="min-w-0">
              <p className="truncate font-medium">{s.name}</p>
              <p className="text-xs text-muted-foreground">
                <Money value={s.equity} /> · <Pct value={s.return_pct} />
              </p>
            </div>
            <StatusBadge status={s.status} />
          </Link>
        ))}
        {query.isPending ? <Skeleton className="h-32 w-full" /> : null}
        <Button asChild variant="link" className="px-0">
          <Link href="/paper">
            All sessions <ArrowRight />
          </Link>
        </Button>
      </CardContent>
    </Card>
  );
}

function QuickActions() {
  const actions = [
    { href: "/strategies", icon: Lightbulb, title: "Explore strategies", text: "See the exact buy and sell rules." },
    { href: "/backtests/new", icon: FlaskConical, title: "Run a backtest", text: "Simulate a strategy on historical data." },
    { href: "/paper", icon: Radio, title: "Paper trade live", text: "Forward-test with live market data." },
    { href: "/market-data", icon: Activity, title: "Import market data", text: "Upload your own OHLCV CSV." },
  ];
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Quick actions</CardTitle>
      </CardHeader>
      <CardContent className="grid gap-2">
        {actions.map(({ href, icon: Icon, title, text }) => (
          <Link key={href} href={href} className="flex items-center gap-3 rounded-lg border p-3 transition-colors hover:bg-muted/50">
            <span className="flex size-9 items-center justify-center rounded-lg bg-primary/15 text-primary">
              <Icon className="size-4" aria-hidden="true" />
            </span>
            <span className="text-sm">
              <span className="block font-medium">{title}</span>
              <span className="text-xs text-muted-foreground">{text}</span>
            </span>
          </Link>
        ))}
      </CardContent>
    </Card>
  );
}
