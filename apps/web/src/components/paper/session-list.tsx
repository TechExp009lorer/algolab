"use client";

import Link from "next/link";

import { EmptyState, ErrorState, SkeletonRows } from "@/components/common/states";
import { StatusBadge } from "@/components/common/status-badge";
import { Money, Pct } from "@/components/common/values";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatRelative } from "@/lib/format";
import { usePaperSessions } from "@/lib/queries";

export function SessionList() {
  const query = usePaperSessions();
  return (
    <Card className="py-0">
      <CardHeader className="pt-6">
        <CardTitle>Your sessions</CardTitle>
      </CardHeader>
      <CardContent className="p-0 pb-2">
        {query.isPending ? (
          <SkeletonRows rows={4} className="px-6" />
        ) : query.isError ? (
          <ErrorState error={query.error} onRetry={() => void query.refetch()} className="m-6" />
        ) : query.data.length === 0 ? (
          <EmptyState title="No paper-trading sessions yet" description="Create one above to forward-test a strategy on live market data." className="m-6" />
        ) : (
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="pl-6">Session</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Data</TableHead>
                  <TableHead className="text-right">Equity</TableHead>
                  <TableHead className="text-right">Return</TableHead>
                  <TableHead className="pr-6">Last tick</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {query.data.map((s) => (
                  <TableRow key={s.id}>
                    <TableCell className="min-w-64 pl-6">
                      <Link href={`/paper/${s.id}`} className="font-medium hover:underline">
                        {s.name}
                      </Link>
                      <p className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                        {s.strategy_name} · {s.instrument} · {s.interval} · {s.source_name}
                        {s.is_synthetic_feed ? (
                          <Badge variant="outline" className="h-4 border-warning/50 px-1 text-[10px] text-warning">
                            SIMULATED
                          </Badge>
                        ) : null}
                      </p>
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={s.status} />
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={s.data_status} />
                    </TableCell>
                    <TableCell className="text-right">
                      <Money value={s.equity} />
                    </TableCell>
                    <TableCell className="text-right">
                      <Pct value={s.return_pct} />
                    </TableCell>
                    <TableCell className="pr-6 text-xs whitespace-nowrap text-muted-foreground">{formatRelative(s.last_tick_at)}</TableCell>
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
