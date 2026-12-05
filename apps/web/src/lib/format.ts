/**
 * Display formatting. Monetary values arrive from the API as exact decimal strings; they are only
 * converted to numbers for display rounding and charts — never for calculations.
 */

export type Numeric = string | number | null | undefined;

export function toNumber(value: Numeric): number | null {
  if (value === null || value === undefined || value === "") return null;
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : null;
}

export function formatMoney(
  value: Numeric,
  { sign = false, compact = false, decimals = 2 }: { sign?: boolean; compact?: boolean; decimals?: number } = {},
): string {
  const n = toNumber(value);
  if (n === null) return "—";
  const formatted = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    notation: compact ? "compact" : "standard",
    minimumFractionDigits: compact ? 0 : decimals,
    maximumFractionDigits: compact ? 1 : decimals,
    signDisplay: sign ? "exceptZero" : "auto",
  }).format(n);
  return formatted;
}

export function formatPct(value: Numeric, { sign = true, decimals = 2 }: { sign?: boolean; decimals?: number } = {}): string {
  const n = toNumber(value);
  if (n === null) return "—";
  const fixed = n.toFixed(decimals);
  const prefix = sign && n > 0 ? "+" : "";
  return `${prefix}${fixed}%`;
}

export function formatNumber(value: Numeric, decimals = 2): string {
  const n = toNumber(value);
  if (n === null) return "—";
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: decimals, minimumFractionDigits: 0 }).format(n);
}

/** Quantities keep their exact precision (up to 8 dp for crypto) without trailing zeros. */
export function formatQty(value: Numeric): string {
  if (value === null || value === undefined || value === "") return "—";
  const text = String(value);
  if (!text.includes(".")) return Number(text).toLocaleString("en-US");
  const [whole, frac] = text.split(".");
  const trimmed = frac.replace(/0+$/, "").slice(0, 8);
  return trimmed ? `${Number(whole).toLocaleString("en-US")}.${trimmed}` : Number(whole).toLocaleString("en-US");
}

export function formatPrice(value: Numeric): string {
  const n = toNumber(value);
  if (n === null) return "—";
  // sub-dollar prices need more precision; zero (e.g. an axis tick) does not
  const decimals = n === 0 || Math.abs(n) >= 1 ? 2 : 6;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(n);
}

export type Tone = "positive" | "negative" | "neutral";

export function tone(value: Numeric): Tone {
  const n = toNumber(value);
  if (n === null || n === 0) return "neutral";
  return n > 0 ? "positive" : "negative";
}

export const TONE_CLASS: Record<Tone, string> = {
  positive: "text-positive",
  negative: "text-negative",
  neutral: "text-muted-foreground",
};

function dateFormatter(timeZone: string | undefined, options: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
  try {
    return new Intl.DateTimeFormat("en-US", { ...options, timeZone });
  } catch {
    return new Intl.DateTimeFormat("en-US", options);
  }
}

export function formatDateTime(iso: string | null | undefined, timeZone?: string): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return dateFormatter(timeZone, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(date);
}

export function formatDate(iso: string | null | undefined, timeZone?: string): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return dateFormatter(timeZone ?? "UTC", { year: "numeric", month: "short", day: "2-digit" }).format(date);
}

export function formatRelative(iso: string | null | undefined, now: Date = new Date()): string {
  if (!iso) return "never";
  const seconds = Math.round((now.getTime() - new Date(iso).getTime()) / 1000);
  if (seconds < 0) return "just now";
  if (seconds < 60) return `${seconds}s ago`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

/** Inclusive UTC date-range label for backtest windows (end is exclusive in the API). */
export function formatWindow(startIso: string, endExclusiveIso: string): string {
  const end = new Date(new Date(endExclusiveIso).getTime() - 1000);
  return `${formatDate(startIso)} → ${formatDate(end.toISOString())}`;
}

export function titleCase(text: string): string {
  return text.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}
