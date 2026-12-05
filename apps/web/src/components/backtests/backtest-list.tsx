"use client";

import { FlaskConical, GitCompare, Search } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Pagination } from "@/components/common/pagination";
import { SortHeader, type SortState } from "@/components/common/sort-header";
import { EmptyState, ErrorState, SkeletonRows } from "@/components/common/states";
import { StatusBadge } from "@/components/common/status-badge";
import { Money, Pct } from "@/components/common/values";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatDateTime, formatPct, formatWindow } from "@/lib/format";
import { useBacktests, useMe, useStrategies } from "@/lib/queries";
import { useDebounced } from "@/lib/use-debounced";
import { useKeyedPage } from "@/lib/use-keyed-page";

export function BacktestList() {
  const router = useRouter();
  const me = useMe();
  const strategies = useStrategies();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("all");
  const [strategyId, setStrategyId] = useState("all");
  const [sort, setSort] = useState<SortState>({ sort: "created_at", order: "desc" });
  const [selected, setSelected] = useState<string[]>([]);
  const search = useDebounced(q);
  const [page, setPage] = useKeyedPage(`${search}|${status}|${strategyId}|${sort.sort}|${sort.order}`);
  const query = useBacktests({
    page,
    page_size: 15,
    q: search,
    status: status === "all" ? undefined : status,
    strategy_id: strategyId === "all" ? undefined : strategyId,
    sort: sort.sort,
    order: sort.order,
  });
  const tz = me.data?.settings.display_timezone;


  const toggle = (id: string, checked: boolean) =>
    setSelected((prev) => (checked ? [...prev, id].slice(-6) : prev.filter((x) => x !== id)));

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-center">
        <div className="relative md:w-72">
          <Search className="absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name or symbol" className="pl-8" aria-label="Search backtests" />
        </div>
        <Select value={status} onValueChange={setStatus}>
          <SelectTrigger className="md:w-40" aria-label="Filter by status">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All statuses</SelectItem>
            {["completed", "running", "queued", "failed", "cancelled"].map((s) => (
              <SelectItem key={s} value={s}>
                {s[0].toUpperCase() + s.slice(1)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={strategyId} onValueChange={setStrategyId}>
          <SelectTrigger className="md:w-56" aria-label="Filter by strategy">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All strategies</SelectItem>
            {(strategies.data ?? []).map((s) => (
              <SelectItem key={s.id} value={s.id}>
                {s.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <div className="flex gap-2 md:ml-auto">
          <Button
            variant="outline"
            disabled={selected.length < 2}
            onClick={() => router.push(`/backtests/compare?${selected.map((id) => `ids=${id}`).join("&")}`)}
          >
            <GitCompare /> Compare ({selected.length})
          </Button>
          <Button asChild>
            <Link href="/backtests/new">
              <FlaskConical /> New backtest
            </Link>
          </Button>
        </div>
      </div>

      {query.isPending ? (
        <SkeletonRows rows={8} />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : query.data.total === 0 ? (
        <EmptyState
          title={search || status !== "all" || strategyId !== "all" ? "No backtests match these filters" : "No backtests yet"}
          description="Run a historical simulation of a strategy on demo or real market data."
          action={
            <Button asChild>
              <Link href="/backtests/new">
                <FlaskConical /> Run your first backtest
              </Link>
            </Button>
          }
        />
      ) : (
        <Card className="py-0">
          <CardContent className="overflow-x-auto p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-10">
                    <span className="sr-only">Select for comparison</span>
                  </TableHead>
                  <SortHeader column="name" state={sort} onSort={setSort}>Backtest</SortHeader>
                  <TableHead>Status</TableHead>
                  <SortHeader column="return_pct" state={sort} onSort={setSort} align="right">Return</SortHeader>
                  <TableHead className="text-right">Buy &amp; hold</TableHead>
                  <SortHeader column="net_pnl" state={sort} onSort={setSort} align="right">Net P&amp;L</SortHeader>
                  <SortHeader column="max_drawdown_pct" state={sort} onSort={setSort} align="right">Max DD</SortHeader>
                  <SortHeader column="win_rate_pct" state={sort} onSort={setSort} align="right">Win rate</SortHeader>
                  <SortHeader column="created_at" state={sort} onSort={setSort}>Created</SortHeader>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.items.map((b) => (
                  <TableRow key={b.id} className="cursor-pointer" onClick={() => router.push(`/backtests/${b.id}`)}>
                    <TableCell onClick={(e) => e.stopPropagation()}>
                      <Checkbox
                        checked={selected.includes(b.id)}
                        disabled={b.status !== "completed"}
                        onCheckedChange={(c) => toggle(b.id, c === true)}
                        aria-label={`Select ${b.name} for comparison`}
                      />
                    </TableCell>
                    <TableCell className="min-w-64">
                      <Link href={`/backtests/${b.id}`} className="font-medium hover:underline" onClick={(e) => e.stopPropagation()}>
                        {b.name}
                      </Link>
                      <p className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                        {b.instrument} · {b.interval} · {formatWindow(b.start_at, b.end_at)}
                        {b.is_demo_data ? (
                          <Badge variant="outline" className="h-4 border-warning/50 px-1 text-[10px] text-warning">
                            DEMO
                          </Badge>
                        ) : null}
                      </p>
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={b.status} />
                    </TableCell>
                    <TableCell className="text-right">{b.return_pct === null ? "—" : <Pct value={b.return_pct} />}</TableCell>
                    <TableCell className="text-right">{b.benchmark_return_pct === null ? "—" : <Pct value={b.benchmark_return_pct} />}</TableCell>
                    <TableCell className="text-right">{b.net_pnl === null ? "—" : <Money value={b.net_pnl} signed colored />}</TableCell>
                    <TableCell className="num text-right">{b.max_drawdown_pct === null ? "—" : formatPct(b.max_drawdown_pct, { sign: false })}</TableCell>
                    <TableCell className="num text-right">{b.win_rate_pct === null ? "—" : formatPct(b.win_rate_pct, { sign: false })}</TableCell>
                    <TableCell className="num text-xs whitespace-nowrap text-muted-foreground">{formatDateTime(b.created_at, tz)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
      {query.data && query.data.pages > 1 ? (
        <Pagination page={query.data.page} pages={query.data.pages} total={query.data.total} onPageChange={setPage} label="backtests" />
      ) : null}
    </div>
  );
}
