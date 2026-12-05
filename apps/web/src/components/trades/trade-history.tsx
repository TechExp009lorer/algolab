"use client";

import { Download, Search, X } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";

import { Pagination } from "@/components/common/pagination";
import { SortHeader, type SortState } from "@/components/common/sort-header";
import { EmptyState, ErrorState, SkeletonRows } from "@/components/common/states";
import { Money, Side } from "@/components/common/values";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { buildUrl } from "@/lib/api";
import { formatDateTime, formatPrice, formatQty } from "@/lib/format";
import { useInstruments, useMe, useStrategies, useTradeHistory } from "@/lib/queries";
import { useDebounced } from "@/lib/use-debounced";
import { useKeyedPage } from "@/lib/use-keyed-page";

const ALL = "all";

export function TradeHistory() {
  const me = useMe();
  const instruments = useInstruments();
  const strategies = useStrategies();
  const [q, setQ] = useState("");
  const [side, setSide] = useState(ALL);
  const [kind, setKind] = useState(ALL);
  const [instrument, setInstrument] = useState(ALL);
  const [strategyId, setStrategyId] = useState(ALL);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [sort, setSort] = useState<SortState>({ sort: "filled_at", order: "desc" });
  const search = useDebounced(q);
  const tz = me.data?.settings.display_timezone;

  const filters = useMemo(
    () => ({
      q: search,
      side: side === ALL ? undefined : side,
      kind: kind === ALL ? undefined : kind,
      instrument: instrument === ALL ? undefined : instrument,
      strategy_id: strategyId === ALL ? undefined : strategyId,
      start_date: startDate || undefined,
      end_date: endDate || undefined,
      sort: sort.sort,
      order: sort.order,
    }),
    [search, side, kind, instrument, strategyId, startDate, endDate, sort],
  );
  const [page, setPage] = useKeyedPage(JSON.stringify(filters));
  const query = useTradeHistory({ ...filters, page, page_size: 25 });
  const active = search || side !== ALL || kind !== ALL || instrument !== ALL || strategyId !== ALL || startDate || endDate;
  const reset = () => {
    setQ("");
    setSide(ALL);
    setKind(ALL);
    setInstrument(ALL);
    setStrategyId(ALL);
    setStartDate("");
    setEndDate("");
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="grid gap-3 md:grid-cols-4 xl:grid-cols-8">
          <div className="relative md:col-span-2">
            <Label htmlFor="trade-search" className="sr-only">
              Search trades
            </Label>
            <Search className="absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
            <Input id="trade-search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search symbol, strategy, run, signal" className="pl-8" />
          </div>
          <Select value={side} onValueChange={setSide}>
            <SelectTrigger aria-label="Side" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>Buys &amp; sells</SelectItem>
              <SelectItem value="buy">Buys</SelectItem>
              <SelectItem value="sell">Sells</SelectItem>
            </SelectContent>
          </Select>
          <Select value={kind} onValueChange={setKind}>
            <SelectTrigger aria-label="Simulation type" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>All simulations</SelectItem>
              <SelectItem value="backtest">Backtests</SelectItem>
              <SelectItem value="paper">Paper trading</SelectItem>
            </SelectContent>
          </Select>
          <Select value={instrument} onValueChange={setInstrument}>
            <SelectTrigger aria-label="Instrument" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>All instruments</SelectItem>
              {(instruments.data ?? []).map((i) => (
                <SelectItem key={i.symbol} value={i.symbol}>
                  {i.symbol}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select value={strategyId} onValueChange={setStrategyId}>
            <SelectTrigger aria-label="Strategy" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>All strategies</SelectItem>
              {(strategies.data ?? []).map((s) => (
                <SelectItem key={s.id} value={s.id}>
                  {s.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} aria-label="From date" />
          <Input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} aria-label="To date" />
          <div className="flex gap-2 md:col-span-4 xl:col-span-8">
            {active ? (
              <Button variant="ghost" size="sm" onClick={reset}>
                <X /> Clear filters
              </Button>
            ) : null}
            <Button asChild variant="outline" size="sm" className="ml-auto">
              <a href={buildUrl("/trades/export.csv", filters)} download>
                <Download /> Export CSV
              </a>
            </Button>
          </div>
        </CardContent>
      </Card>

      {query.isPending ? (
        <SkeletonRows rows={10} />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : query.data.total === 0 ? (
        <EmptyState
          title={active ? "No trades match these filters" : "No trades yet"}
          description="Executed simulated fills from backtests and paper-trading sessions appear here."
        />
      ) : (
        <>
          <Card className="py-0">
            <CardContent className="overflow-x-auto p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <SortHeader column="filled_at" state={sort} onSort={setSort} className="pl-6">
                      Time
                    </SortHeader>
                    <SortHeader column="instrument" state={sort} onSort={setSort}>
                      Instrument
                    </SortHeader>
                    <TableHead>Strategy / simulation</TableHead>
                    <TableHead>Side</TableHead>
                    <SortHeader column="quantity" state={sort} onSort={setSort} align="right">
                      Quantity
                    </SortHeader>
                    <SortHeader column="price" state={sort} onSort={setSort} align="right">
                      Fill price
                    </SortHeader>
                    <SortHeader column="notional" state={sort} onSort={setSort} align="right">
                      Notional
                    </SortHeader>
                    <SortHeader column="fee" state={sort} onSort={setSort} align="right">
                      Fee
                    </SortHeader>
                    <SortHeader column="realized_pnl" state={sort} onSort={setSort} align="right" className="pr-6">
                      Realized P&amp;L
                    </SortHeader>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {query.data.items.map((t) => (
                    <TableRow key={t.fill_id}>
                      <TableCell className="num pl-6 whitespace-nowrap">{formatDateTime(t.filled_at, tz)}</TableCell>
                      <TableCell className="font-medium">{t.instrument}</TableCell>
                      <TableCell className="min-w-56">
                        <span className="block">{t.strategy_name}</span>
                        <Link
                          href={t.simulation_kind === "backtest" ? `/backtests/${t.simulation_id}` : `/paper/${t.simulation_id}`}
                          className="text-xs text-muted-foreground hover:underline"
                        >
                          <Badge variant="outline" className="mr-1 h-4 px-1 text-[10px]">
                            {t.simulation_kind === "backtest" ? "BACKTEST" : "PAPER"}
                          </Badge>
                          {t.simulation_name}
                        </Link>
                      </TableCell>
                      <TableCell>
                        <Side side={t.side} />
                      </TableCell>
                      <TableCell className="num text-right">{formatQty(t.quantity)}</TableCell>
                      <TableCell className="num text-right">{formatPrice(t.price)}</TableCell>
                      <TableCell className="text-right">
                        <Money value={t.notional} />
                      </TableCell>
                      <TableCell className="text-right">
                        <Money value={t.fee} />
                      </TableCell>
                      <TableCell className="pr-6 text-right">
                        {t.realized_pnl === null ? <span className="text-muted-foreground">—</span> : <Money value={t.realized_pnl} signed colored />}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
          <Pagination page={query.data.page} pages={query.data.pages} total={query.data.total} onPageChange={setPage} label="trades" />
        </>
      )}
    </div>
  );
}
