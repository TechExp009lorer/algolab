"use client";

import { AlertTriangle, CircleCheck, Info, OctagonX } from "lucide-react";

import { Pagination } from "@/components/common/pagination";
import { SortHeader, type SortState } from "@/components/common/sort-header";
import { EmptyState, ErrorState, SkeletonRows } from "@/components/common/states";
import { StatusBadge } from "@/components/common/status-badge";
import { Money, Pct, Side } from "@/components/common/values";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatDateTime, formatPrice, formatQty, titleCase } from "@/lib/format";
import type { Fill, Order, Page, SimEvent, Trade } from "@/lib/types";
import { cn } from "@/lib/utils";

type QueryLike<T> = { data?: Page<T>; isPending: boolean; isError: boolean; error: unknown; refetch: () => unknown };

function TableFrame<T>({
  query,
  empty,
  children,
  onPage,
  label,
}: {
  query: QueryLike<T>;
  empty: string;
  children: (items: T[]) => React.ReactNode;
  onPage?: (page: number) => void;
  label: string;
}) {
  if (query.isPending) return <SkeletonRows rows={6} />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  const page = query.data;
  if (!page || page.total === 0) return <EmptyState title={empty} />;
  return (
    <div className="space-y-3">
      <div className="overflow-x-auto rounded-lg border">{children(page.items)}</div>
      {onPage && page.pages > 1 ? (
        <Pagination page={page.page} pages={page.pages} total={page.total} onPageChange={onPage} label={label} />
      ) : (
        <p className="text-xs text-muted-foreground">{page.total.toLocaleString()} {label}</p>
      )}
    </div>
  );
}

export function TradesTable({
  query,
  sort,
  onSort,
  onPage,
  timeZone,
}: {
  query: QueryLike<Trade>;
  sort: SortState;
  onSort: (s: SortState) => void;
  onPage: (p: number) => void;
  timeZone?: string;
}) {
  return (
    <TableFrame query={query} empty="No completed round-trip trades" onPage={onPage} label="trades">
      {(items) => (
        <Table>
          <TableHeader>
            <TableRow>
              <SortHeader column="seq" state={sort} onSort={onSort}>#</SortHeader>
              <SortHeader column="entry_at" state={sort} onSort={onSort}>Entry</SortHeader>
              <SortHeader column="exit_at" state={sort} onSort={onSort}>Exit</SortHeader>
              <TableHead className="text-right">Quantity</TableHead>
              <TableHead className="text-right">Entry price</TableHead>
              <TableHead className="text-right">Exit price</TableHead>
              <TableHead className="text-right">Fees</TableHead>
              <SortHeader column="net_pnl" state={sort} onSort={onSort} align="right">Net P&amp;L</SortHeader>
              <SortHeader column="return_pct" state={sort} onSort={onSort} align="right">Return</SortHeader>
              <TableHead className="text-right">Bars</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((t) => (
              <TableRow key={t.id}>
                <TableCell className="num text-muted-foreground">{t.seq}</TableCell>
                <TableCell className="num whitespace-nowrap">{formatDateTime(t.entry_at, timeZone)}</TableCell>
                <TableCell className="num whitespace-nowrap">{formatDateTime(t.exit_at, timeZone)}</TableCell>
                <TableCell className="num text-right">{formatQty(t.quantity)}</TableCell>
                <TableCell className="num text-right">{formatPrice(t.entry_price)}</TableCell>
                <TableCell className="num text-right">{formatPrice(t.exit_price)}</TableCell>
                <TableCell className="text-right"><Money value={t.fees} /></TableCell>
                <TableCell className="text-right"><Money value={t.net_pnl} signed colored /></TableCell>
                <TableCell className="text-right"><Pct value={t.return_pct} /></TableCell>
                <TableCell className="num text-right text-muted-foreground">{t.bars_held ?? "—"}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </TableFrame>
  );
}

export function FillsTable({ query, onPage, timeZone }: { query: QueryLike<Fill>; onPage: (p: number) => void; timeZone?: string }) {
  return (
    <TableFrame query={query} empty="No fills yet" onPage={onPage} label="fills">
      {(items) => (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>#</TableHead>
              <TableHead>Filled at</TableHead>
              <TableHead>Side</TableHead>
              <TableHead className="text-right">Quantity</TableHead>
              <TableHead className="text-right">Fill price</TableHead>
              <TableHead className="text-right">Reference</TableHead>
              <TableHead className="text-right">Notional</TableHead>
              <TableHead className="text-right">Fee</TableHead>
              <TableHead className="text-right">Realized P&amp;L</TableHead>
              <TableHead>Price source</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((f) => (
              <TableRow key={f.id}>
                <TableCell className="num text-muted-foreground">{f.seq}</TableCell>
                <TableCell className="num whitespace-nowrap">{formatDateTime(f.filled_at, timeZone)}</TableCell>
                <TableCell><Side side={f.side} /></TableCell>
                <TableCell className="num text-right">{formatQty(f.quantity)}</TableCell>
                <TableCell className="num text-right">{formatPrice(f.price)}</TableCell>
                <TableCell className="num text-right text-muted-foreground">{formatPrice(f.reference_price)}</TableCell>
                <TableCell className="text-right"><Money value={f.notional} /></TableCell>
                <TableCell className="text-right"><Money value={f.fee} /></TableCell>
                <TableCell className="text-right">
                  {f.realized_pnl === null ? <span className="text-muted-foreground">—</span> : <Money value={f.realized_pnl} signed colored />}
                </TableCell>
                <TableCell className="text-xs whitespace-nowrap text-muted-foreground">
                  {f.price_source === "next_candle_open" ? "Next candle open" : "Live quote"}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </TableFrame>
  );
}

export function OrdersTable({ query, onPage, timeZone }: { query: QueryLike<Order>; onPage: (p: number) => void; timeZone?: string }) {
  return (
    <TableFrame query={query} empty="No orders were created" onPage={onPage} label="orders">
      {(items) => (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>#</TableHead>
              <TableHead>Decided at</TableHead>
              <TableHead>Side</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Requested</TableHead>
              <TableHead>Reason</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((o) => (
              <TableRow key={o.id}>
                <TableCell className="num text-muted-foreground">{o.seq}</TableCell>
                <TableCell className="num whitespace-nowrap">{formatDateTime(o.decision_at, timeZone)}</TableCell>
                <TableCell><Side side={o.side} /></TableCell>
                <TableCell><StatusBadge status={o.status} /></TableCell>
                <TableCell className="num text-right">
                  {o.requested_notional !== null ? <Money value={o.requested_notional} /> : `${formatQty(o.requested_quantity)} units`}
                </TableCell>
                <TableCell className="max-w-md text-xs text-muted-foreground">
                  <span className="text-foreground/80">{o.description}</span>
                  {o.status_reason ? <span className="block text-warning">{o.status_reason}</span> : null}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </TableFrame>
  );
}

const SEVERITY_ICON = { info: Info, warning: AlertTriangle, error: OctagonX } as const;

export function EventsList({ query, onPage, timeZone }: { query: QueryLike<SimEvent>; onPage: (p: number) => void; timeZone?: string }) {
  return (
    <TableFrame query={query} empty="No events recorded" onPage={onPage} label="events">
      {(items) => (
        <ul className="divide-y" aria-label="Simulation events">
          {items.map((e) => {
            const Icon = e.type === "order_filled" ? CircleCheck : (SEVERITY_ICON[e.severity as keyof typeof SEVERITY_ICON] ?? Info);
            return (
              <li key={e.id} className="flex gap-3 px-3 py-2.5 text-sm">
                <Icon
                  className={cn(
                    "mt-0.5 size-4 shrink-0",
                    e.type === "order_filled" ? "text-positive" : e.severity === "warning" ? "text-warning" : e.severity === "error" ? "text-negative" : "text-muted-foreground",
                  )}
                  aria-hidden="true"
                />
                <div className="min-w-0 flex-1">
                  <p className="break-words">{e.message}</p>
                  <p className="num text-xs text-muted-foreground">
                    {titleCase(e.type)} · {formatDateTime(e.ts ?? e.created_at, timeZone)}
                  </p>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </TableFrame>
  );
}
