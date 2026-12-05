import { formatMoney, formatPct, type Numeric, tone, TONE_CLASS } from "@/lib/format";
import { cn } from "@/lib/utils";

/** Monetary value; optionally colored green/red by sign (P&L). */
export function Money({
  value,
  signed = false,
  colored = false,
  compact = false,
  className,
}: {
  value: Numeric;
  signed?: boolean;
  colored?: boolean;
  compact?: boolean;
  className?: string;
}) {
  return (
    <span className={cn("num", colored && TONE_CLASS[tone(value)], className)}>
      {formatMoney(value, { sign: signed, compact })}
    </span>
  );
}

export function Pct({
  value,
  colored = true,
  signed = true,
  className,
}: {
  value: Numeric;
  colored?: boolean;
  signed?: boolean;
  className?: string;
}) {
  return <span className={cn("num", colored && TONE_CLASS[tone(value)], className)}>{formatPct(value, { sign: signed })}</span>;
}

export function Side({ side }: { side: string }) {
  const buy = side === "buy";
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md px-1.5 py-0.5 text-xs font-semibold uppercase",
        buy ? "bg-positive/15 text-positive" : "bg-negative/15 text-negative",
      )}
    >
      {side}
    </span>
  );
}
