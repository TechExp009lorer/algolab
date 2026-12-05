import { Activity, ArrowDownRight, BadgePercent, Coins, Gauge, Receipt, Scale, Trophy } from "lucide-react";

import { StatCard } from "@/components/common/stat-card";
import { Money, Pct } from "@/components/common/values";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatMoney, formatNumber, formatPct, formatPrice, formatQty } from "@/lib/format";
import type { Metrics } from "@/lib/types";
import { cn } from "@/lib/utils";

function profitFactorLabel(m: Metrics): string {
  if (m.profit_factor !== null) return formatNumber(m.profit_factor, 2);
  if (m.profit_factor_status === "no_losing_trades") return "∞ (no losses)";
  if (m.profit_factor_status === "no_closed_trades") return "n/a";
  return "—";
}

function sharpeLabel(m: Metrics): string {
  if (m.sharpe_ratio !== null) return formatNumber(m.sharpe_ratio, 2);
  return m.sharpe_status === "insufficient_data" ? "n/a (too few periods)" : "n/a (no volatility)";
}

export function MetricsGrid({ m }: { m: Metrics }) {
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-4" aria-label="Performance summary">
      <StatCard
        label="Net P&L"
        icon={Coins}
        value={<Money value={m.net_pnl} signed colored />}
        hint={<Pct value={m.return_pct} />}
      />
      <StatCard label="Ending equity" icon={Scale} value={<Money value={m.ending_equity} />} hint={`from ${formatMoney(m.starting_capital)}`} />
      <StatCard
        label="Max drawdown"
        icon={ArrowDownRight}
        value={<span className={cn(Number(m.max_drawdown_pct) > 0 && "text-negative")}>{formatPct(m.max_drawdown_pct, { sign: false })}</span>}
        hint={`${formatMoney(m.max_drawdown_amount)} peak-to-trough`}
      />
      <StatCard
        label="Win rate"
        icon={Trophy}
        value={m.win_rate_pct === null ? "n/a" : formatPct(m.win_rate_pct, { sign: false })}
        hint={`${m.winning_trades}W · ${m.losing_trades}L${m.breakeven_trades ? ` · ${m.breakeven_trades} flat` : ""} of ${m.closed_trades} closed`}
      />
      <StatCard label="Profit factor" icon={Gauge} value={profitFactorLabel(m)} hint="gross profit ÷ gross loss" />
      <StatCard
        label="Sharpe ratio"
        icon={Activity}
        value={sharpeLabel(m)}
        hint={`annualized ×√${formatNumber(m.sharpe_periods_per_year, 0)}, rf ${formatPct(Number(m.risk_free_rate_annual) * 100, { sign: false })}`}
      />
      <StatCard
        label="Trades"
        icon={Receipt}
        value={`${m.closed_trades} closed`}
        hint={`${m.fills_total} fills · ${m.orders_total} orders (${m.orders_rejected} rejected, ${m.orders_expired} expired)`}
      />
      <StatCard
        label="Costs"
        icon={BadgePercent}
        value={<Money value={Number(m.total_fees) + Number(m.total_slippage)} />}
        hint={`${formatMoney(m.total_fees)} fees · ${formatMoney(m.total_slippage)} slippage`}
      />
    </div>
  );
}

export function BenchmarkCard({ m }: { m: Metrics }) {
  const ok = m.benchmark_status === "ok";
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Strategy vs buy &amp; hold</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {ok ? (
          <>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <p className="text-xs text-muted-foreground">Strategy</p>
                <Pct value={m.return_pct} className="text-lg font-semibold" />
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Buy &amp; hold</p>
                <Pct value={m.benchmark_return_pct} className="text-lg font-semibold" />
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Excess</p>
                <Pct value={m.excess_return_pct} className="text-lg font-semibold" />
              </div>
            </div>
            <p className="text-xs text-muted-foreground">
              Benchmark buys {formatQty(m.benchmark_quantity)} units at the first eligible execution price ({formatPrice(m.benchmark_entry_price)},
              same fees and slippage) and holds to the end. Benchmark max drawdown {formatPct(m.benchmark_max_drawdown_pct, { sign: false })}; strategy
              exposure {formatPct(m.exposure_pct, { sign: false })} of candles.
            </p>
          </>
        ) : (
          <p className="text-muted-foreground">
            Buy-and-hold benchmark unavailable ({m.benchmark_status.replace(/_/g, " ")}).
          </p>
        )}
      </CardContent>
    </Card>
  );
}
