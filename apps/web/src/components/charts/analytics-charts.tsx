"use client";

import { useTheme } from "next-themes";
import { useMemo } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { paletteFor } from "@/components/charts/chart-theme";
import { formatMoney, formatPct, toNumber } from "@/lib/format";
import type { EquityPoint, Trade } from "@/lib/types";

function timeFormatter(spanSeconds: number) {
  return (t: number) => {
    const d = new Date(t * 1000);
    if (spanSeconds > 2 * 365 * 86400) return d.toLocaleDateString("en-US", { month: "short", year: "2-digit", timeZone: "UTC" });
    if (spanSeconds > 3 * 86400) return d.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
    return d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "UTC" });
  };
}

function fullTime(t: number) {
  return `${new Date(t * 1000).toISOString().replace("T", " ").slice(0, 16)} UTC`;
}

function usePalette() {
  const { resolvedTheme } = useTheme();
  return paletteFor(resolvedTheme);
}

function useTooltipStyle() {
  const p = usePalette();
  return {
    contentStyle: { background: p.tooltipBg, border: `1px solid ${p.tooltipBorder}`, borderRadius: 8, fontSize: 12 },
    labelStyle: { color: p.muted },
    itemStyle: { color: p.text },
  };
}

export function EquityChart({ points, height = 300 }: { points: EquityPoint[]; height?: number }) {
  const p = usePalette();
  const tooltip = useTooltipStyle();
  const span = points.length > 1 ? points[points.length - 1].time - points[0].time : 0;
  const hasBenchmark = points.some((pt) => pt.benchmark !== null && pt.benchmark !== undefined);
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={points} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
        <defs>
          <linearGradient id="equityFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={p.primary} stopOpacity={0.35} />
            <stop offset="100%" stopColor={p.primary} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke={p.grid} vertical={false} />
        <XAxis dataKey="time" type="number" domain={["dataMin", "dataMax"]} tickFormatter={timeFormatter(span)} stroke={p.muted} fontSize={11} minTickGap={40} />
        <YAxis tickFormatter={(v: number) => formatMoney(v, { compact: true })} stroke={p.muted} fontSize={11} width={64} domain={["auto", "auto"]} />
        <Tooltip {...tooltip} labelFormatter={(t) => fullTime(Number(t))} formatter={(v) => formatMoney(Number(v))} />
        <Legend wrapperStyle={{ fontSize: 12, color: p.muted }} />
        <Area type="monotone" dataKey="equity" name="Strategy equity" stroke={p.primary} strokeWidth={2} fill="url(#equityFill)" isAnimationActive={false} />
        {hasBenchmark ? (
          <Line type="monotone" dataKey="benchmark" name="Buy & hold" stroke={p.benchmark} strokeWidth={1.5} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
        ) : null}
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function DrawdownChart({ points, height = 180 }: { points: EquityPoint[]; height?: number }) {
  const p = usePalette();
  const tooltip = useTooltipStyle();
  const data = useMemo(() => points.map((pt) => ({ time: pt.time, drawdown: -(pt.drawdown_pct ?? 0) })), [points]);
  const span = points.length > 1 ? points[points.length - 1].time - points[0].time : 0;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
        <CartesianGrid stroke={p.grid} vertical={false} />
        <XAxis dataKey="time" type="number" domain={["dataMin", "dataMax"]} tickFormatter={timeFormatter(span)} stroke={p.muted} fontSize={11} minTickGap={40} />
        <YAxis tickFormatter={(v: number) => `${v.toFixed(0)}%`} stroke={p.muted} fontSize={11} width={48} />
        <Tooltip {...tooltip} labelFormatter={(t) => fullTime(Number(t))} formatter={(v) => [`${Number(v).toFixed(2)}%`, "Drawdown"]} />
        <Area type="monotone" dataKey="drawdown" stroke={p.down} fill={p.down} fillOpacity={0.25} strokeWidth={1.5} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export type ReturnSeries = { key: string; name: string; data: { time: number; value: number | null }[]; dashed?: boolean };

export function ReturnsChart({ series, height = 300 }: { series: ReturnSeries[]; height?: number }) {
  const p = usePalette();
  const tooltip = useTooltipStyle();
  const merged = useMemo(() => {
    const byTime = new Map<number, Record<string, number | null>>();
    for (const s of series) {
      for (const pt of s.data) {
        const row = byTime.get(pt.time) ?? { time: pt.time };
        row[s.key] = pt.value;
        byTime.set(pt.time, row);
      }
    }
    return [...byTime.values()].sort((a, b) => (a.time as number) - (b.time as number));
  }, [series]);
  const times = merged.map((r) => r.time as number);
  const span = times.length > 1 ? times[times.length - 1] - times[0] : 0;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={merged} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
        <CartesianGrid stroke={p.grid} vertical={false} />
        <XAxis dataKey="time" type="number" domain={["dataMin", "dataMax"]} tickFormatter={timeFormatter(span)} stroke={p.muted} fontSize={11} minTickGap={40} />
        <YAxis tickFormatter={(v: number) => `${v.toFixed(0)}%`} stroke={p.muted} fontSize={11} width={52} />
        <ReferenceLine y={0} stroke={p.border} />
        <Tooltip {...tooltip} labelFormatter={(t) => fullTime(Number(t))} formatter={(v) => formatPct(Number(v))} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        {series.map((s, i) => (
          <Line
            key={s.key}
            type="monotone"
            dataKey={s.key}
            name={s.name}
            stroke={p.series[i % p.series.length]}
            strokeDasharray={s.dashed ? "5 4" : undefined}
            strokeWidth={s.dashed ? 1.5 : 2}
            dot={false}
            connectNulls
            isAnimationActive={false}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}

export function TradeDistributionChart({ trades, height = 220 }: { trades: Trade[]; height?: number }) {
  const p = usePalette();
  const tooltip = useTooltipStyle();
  const buckets = useMemo(() => {
    const returns = trades.map((t) => toNumber(t.return_pct) ?? 0);
    if (!returns.length) return [];
    const maxAbs = Math.max(1, ...returns.map(Math.abs));
    const width = maxAbs <= 5 ? 1 : maxAbs <= 20 ? 2.5 : maxAbs <= 50 ? 5 : 10;
    const map = new Map<number, number>();
    for (const r of returns) {
      const b = Math.floor(r / width) * width;
      map.set(b, (map.get(b) ?? 0) + 1);
    }
    return [...map.entries()]
      .sort((a, b) => a[0] - b[0])
      .map(([start, count]) => ({ label: `${start >= 0 ? "+" : ""}${start}%`, start, count }));
  }, [trades]);
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={buckets} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={p.grid} vertical={false} />
        <XAxis dataKey="label" stroke={p.muted} fontSize={11} />
        <YAxis allowDecimals={false} stroke={p.muted} fontSize={11} width={32} />
        <Tooltip {...tooltip} formatter={(v) => [v, "Trades"]} labelFormatter={(l) => `Return bucket from ${l}`} />
        <Bar dataKey="count" radius={[4, 4, 0, 0]} isAnimationActive={false}>
          {buckets.map((b) => (
            <Cell key={b.start} fill={b.start >= 0 ? p.up : p.down} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function AllocationChart({ slices, height = 220 }: { slices: { label: string; value: number }[]; height?: number }) {
  const p = usePalette();
  const tooltip = useTooltipStyle();
  const data = slices.filter((s) => s.value > 0);
  return (
    <ResponsiveContainer width="100%" height={height}>
      <PieChart>
        <Pie data={data} dataKey="value" nameKey="label" innerRadius="58%" outerRadius="85%" paddingAngle={2} isAnimationActive={false} stroke="none">
          {data.map((s, i) => (
            <Cell key={s.label} fill={p.series[i % p.series.length]} />
          ))}
        </Pie>
        <Tooltip {...tooltip} formatter={(v) => formatMoney(Number(v))} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
      </PieChart>
    </ResponsiveContainer>
  );
}

export function ValueChart({ points, height = 260, label = "Portfolio value" }: { points: { time: number; value: number }[]; height?: number; label?: string }) {
  const p = usePalette();
  const tooltip = useTooltipStyle();
  const span = points.length > 1 ? points[points.length - 1].time - points[0].time : 0;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={points} margin={{ top: 8, right: 12, left: 4, bottom: 0 }}>
        <defs>
          <linearGradient id="valueFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={p.primary} stopOpacity={0.3} />
            <stop offset="100%" stopColor={p.primary} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke={p.grid} vertical={false} />
        <XAxis dataKey="time" type="number" domain={["dataMin", "dataMax"]} tickFormatter={timeFormatter(span)} stroke={p.muted} fontSize={11} minTickGap={40} />
        <YAxis tickFormatter={(v: number) => formatMoney(v, { compact: true })} stroke={p.muted} fontSize={11} width={64} domain={["auto", "auto"]} />
        <Tooltip {...tooltip} labelFormatter={(t) => fullTime(Number(t))} formatter={(v) => [formatMoney(Number(v)), label]} />
        <Area type="stepAfter" dataKey="value" stroke={p.primary} strokeWidth={2} fill="url(#valueFill)" isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  );
}
