"use client";

import { Banknote, CircleDollarSign, Lock, Percent, Receipt, TrendingUp, Trophy, Wallet } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { LazyAllocationChart, LazyValueChart } from "@/components/charts/lazy";
import { Pagination } from "@/components/common/pagination";
import { StatCard } from "@/components/common/stat-card";
import { EmptyState, ErrorState, SkeletonRows } from "@/components/common/states";
import { StatusBadge } from "@/components/common/status-badge";
import { Money, Pct } from "@/components/common/values";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatDateTime, formatPct, formatPrice, formatQty, formatRelative, titleCase } from "@/lib/format";
import { useLedger, useMe, usePortfolioEquity, usePortfolioSummary, usePositions } from "@/lib/queries";

export function PortfolioView() {
  const summary = usePortfolioSummary();
  const equity = usePortfolioEquity();
  const s = summary.data;
  const loading = summary.isPending;
  return (
    <div className="space-y-6">
      {summary.isError ? <ErrorState error={summary.error} onRetry={() => void summary.refetch()} /> : null}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatCard loading={loading} label="Total value" icon={Wallet} value={<Money value={s?.total_value} />} hint={s ? `since ${formatDateTime(s.epoch_started_at)}` : undefined} />
        <StatCard loading={loading} label="Available cash" icon={Banknote} value={<Money value={s?.available_cash} />} hint="unallocated, main account" />
        <StatCard loading={loading} label="Reserved in sessions" icon={Lock} value={<Money value={s?.reserved_in_sessions} />} hint={s ? `${s.active_sessions} active session(s)` : undefined} />
        <StatCard loading={loading} label="Total return" icon={Percent} value={<Pct value={s?.return_pct} />} hint={s ? <Money value={s.net_pnl} signed colored /> : undefined} />
        <StatCard loading={loading} label="Realized P&L" icon={CircleDollarSign} value={<Money value={s?.realized_pnl} signed colored />} />
        <StatCard loading={loading} label="Unrealized P&L" icon={TrendingUp} value={<Money value={s?.unrealized_pnl} signed colored />} hint={s ? `${s.open_positions} open position(s)` : undefined} />
        <StatCard loading={loading} label="Fees paid" icon={Receipt} value={<Money value={s?.fees_paid} />} />
        <StatCard loading={loading} label="Win rate" icon={Trophy} value={s?.win_rate_pct === null || !s ? "n/a" : formatPct(s.win_rate_pct, { sign: false })} hint={s ? `${s.winning_trades}/${s.completed_trades} round trips` : undefined} />
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Portfolio value over time</CardTitle>
          </CardHeader>
          <CardContent>
            {equity.data ? (
              equity.data.length > 1 ? (
                <LazyValueChart points={equity.data} />
              ) : (
                <EmptyState title="Not enough history yet" description="Snapshots are taken every few minutes and on session changes." className="h-[260px] justify-center" />
              )
            ) : (
              <Skeleton className="h-[260px] w-full" />
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Allocation</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {s ? (
              <>
                <LazyAllocationChart slices={s.allocation.map((a) => ({ label: a.label, value: Number(a.value) }))} />
                <ul className="space-y-1 text-sm">
                  {s.allocation.map((a) => (
                    <li key={a.label} className="flex justify-between">
                      <span className="text-muted-foreground">{a.label}</span>
                      <span className="num">
                        <Money value={a.value} /> · {formatPct(a.pct, { sign: false })}
                      </span>
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <Skeleton className="h-[220px] w-full" />
            )}
          </CardContent>
        </Card>
      </div>
      <PositionsTable />
      <LedgerTable />
    </div>
  );
}

function PositionsTable() {
  const query = usePositions();
  return (
    <Card className="py-0">
      <CardHeader className="pt-6">
        <CardTitle>Open positions</CardTitle>
        <CardDescription>Positions held by live paper-trading sessions, marked at the latest processed price.</CardDescription>
      </CardHeader>
      <CardContent className="p-0 pb-2">
        {query.isPending ? (
          <SkeletonRows rows={3} className="px-6" />
        ) : query.isError ? (
          <ErrorState error={query.error} className="m-6" />
        ) : query.data.length === 0 ? (
          <EmptyState title="No open positions" description="Positions appear here when a paper-trading session buys." className="m-6" />
        ) : (
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="pl-6">Instrument</TableHead>
                  <TableHead>Session</TableHead>
                  <TableHead className="text-right">Quantity</TableHead>
                  <TableHead className="text-right">Avg cost</TableHead>
                  <TableHead className="text-right">Cost basis</TableHead>
                  <TableHead className="text-right">Mark</TableHead>
                  <TableHead className="text-right">Market value</TableHead>
                  <TableHead className="text-right">Unrealized</TableHead>
                  <TableHead className="pr-6 text-right">Allocation</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.map((p) => (
                  <TableRow key={p.session_id}>
                    <TableCell className="pl-6 font-medium">{p.instrument}</TableCell>
                    <TableCell>
                      <Link href={`/paper/${p.session_id}`} className="hover:underline">
                        {p.session_name}
                      </Link>{" "}
                      <StatusBadge status={p.session_status} />
                    </TableCell>
                    <TableCell className="num text-right">{formatQty(p.quantity)}</TableCell>
                    <TableCell className="num text-right">{formatPrice(p.average_cost)}</TableCell>
                    <TableCell className="text-right">
                      <Money value={p.cost_basis} />
                    </TableCell>
                    <TableCell className="num text-right">
                      {formatPrice(p.mark_price)}
                      <span className="block text-xs text-muted-foreground">{formatRelative(p.mark_ts)}</span>
                    </TableCell>
                    <TableCell className="text-right">
                      <Money value={p.market_value} />
                    </TableCell>
                    <TableCell className="text-right">
                      <Money value={p.unrealized_pnl} signed colored /> <Pct value={p.unrealized_pct} className="text-xs" />
                    </TableCell>
                    <TableCell className="num pr-6 text-right">{formatPct(p.allocation_pct, { sign: false })}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function LedgerTable() {
  const [page, setPage] = useState(1);
  const [scope, setScope] = useState("all");
  const me = useMe();
  const tz = me.data?.settings.display_timezone;
  const query = useLedger({ page, page_size: 20, scope });
  return (
    <Card className="py-0">
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3 pt-6">
        <div className="space-y-1">
          <CardTitle>Virtual cash ledger</CardTitle>
          <CardDescription>Every virtual cash movement: deposits, allocations, trades, fees and releases.</CardDescription>
        </div>
        <Select
          value={scope}
          onValueChange={(v) => {
            setScope(v);
            setPage(1);
          }}
        >
          <SelectTrigger className="w-44" aria-label="Ledger scope">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All accounts</SelectItem>
            <SelectItem value="main">Main account</SelectItem>
            <SelectItem value="sessions">Session accounts</SelectItem>
          </SelectContent>
        </Select>
      </CardHeader>
      <CardContent className="space-y-3 p-0 pb-4">
        {query.isPending ? (
          <SkeletonRows rows={5} className="px-6" />
        ) : query.isError ? (
          <ErrorState error={query.error} className="m-6" />
        ) : query.data.total === 0 ? (
          <EmptyState title="No ledger entries" className="m-6" />
        ) : (
          <>
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="pl-6">Time</TableHead>
                    <TableHead>Account</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Description</TableHead>
                    <TableHead className="text-right">Amount</TableHead>
                    <TableHead className="pr-6 text-right">Balance after</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {query.data.items.map((e) => (
                    <TableRow key={e.id}>
                      <TableCell className="num pl-6 whitespace-nowrap">{formatDateTime(e.ts, tz)}</TableCell>
                      <TableCell className="max-w-48 truncate">
                        {e.session_id ? (
                          <Link href={`/paper/${e.session_id}`} className="hover:underline">
                            {e.account_label}
                          </Link>
                        ) : (
                          e.account_label
                        )}
                      </TableCell>
                      <TableCell className="whitespace-nowrap">{titleCase(e.type)}</TableCell>
                      <TableCell className="max-w-md text-sm text-muted-foreground">{e.description}</TableCell>
                      <TableCell className="text-right">
                        <Money value={e.amount} signed colored />
                      </TableCell>
                      <TableCell className="pr-6 text-right">
                        <Money value={e.balance_after} />
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
            <Pagination className="px-6" page={query.data.page} pages={query.data.pages} total={query.data.total} onPageChange={setPage} label="entries" />
          </>
        )}
      </CardContent>
    </Card>
  );
}
