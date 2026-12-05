"use client";

/**
 * Candlestick chart (TradingView Lightweight Charts v5) with volume, indicator overlays, separate
 * RSI / MACD panes and markers for *actual simulated fills* (not just signals).
 *
 * The chart instance is created once per theme/indicator layout and cleaned up on unmount (chart
 * subscriptions are removed and the canvas disposed); data updates call setData() so live charts keep
 * the user's zoom and scroll position.
 */
import {
  CandlestickSeries,
  type CandlestickData,
  ColorType,
  createChart,
  createSeriesMarkers,
  CrosshairMode,
  HistogramSeries,
  type IChartApi,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  LineSeries,
  LineStyle,
  type MouseEventParams,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import { useTheme } from "next-themes";
import { useEffect, useEffectEvent, useMemo, useRef, useState } from "react";

import { paletteFor } from "@/components/charts/chart-theme";
import { formatPrice, formatQty } from "@/lib/format";
import type { Candle, Marker, SeriesSpec, SignalPoint, TimeValue } from "@/lib/types";

type Props = {
  candles: Candle[];
  indicators?: Record<string, TimeValue[]>;
  specs?: SeriesSpec[];
  markers?: Marker[];
  signals?: SignalPoint[];
  showSignals?: boolean;
  rsiLevels?: { oversold: number; overbought: number };
  height?: number;
  ariaLabel?: string;
};

type LegendState = {
  time?: number;
  candle?: Candle;
  values: Record<string, number>;
  fills: Marker[];
};

const PANE_ORDER = ["price", "rsi", "macd"] as const;

function asTime(t: number): UTCTimestamp {
  return t as UTCTimestamp;
}

export function PriceChart({
  candles,
  indicators = {},
  specs = [],
  markers = [],
  signals = [],
  showSignals = false,
  rsiLevels,
  height = 460,
  ariaLabel = "Candlestick chart with simulated trade markers",
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volumeRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const indicatorRefs = useRef<Map<string, ISeriesApi<"Line"> | ISeriesApi<"Histogram">>>(new Map());
  const markersRef = useRef<ISeriesMarkersPluginApi<Time> | null>(null);
  const fittedRef = useRef(false);
  const { resolvedTheme } = useTheme();
  const palette = paletteFor(resolvedTheme);
  const [legend, setLegend] = useState<LegendState>({ values: {}, fills: [] });

  const panes = useMemo(() => {
    const used = new Set<string>(["price", ...specs.map((s) => s.pane)]);
    return PANE_ORDER.filter((p) => used.has(p));
  }, [specs]);
  const layoutKey = `${resolvedTheme}|${specs.map((s) => `${s.key}:${s.pane}:${s.style}`).join(",")}|${rsiLevels?.oversold}-${rsiLevels?.overbought}`;

  const candleByTime = useMemo(() => new Map(candles.map((c) => [c.time, c])), [candles]);
  const fillsByTime = useMemo(() => {
    const map = new Map<number, Marker[]>();
    for (const m of markers) map.set(m.time, [...(map.get(m.time) ?? []), m]);
    return map;
  }, [markers]);
  const valueMaps = useMemo(() => {
    const out = new Map<string, Map<number, number>>();
    for (const [key, points] of Object.entries(indicators)) out.set(key, new Map(points.map((p) => [p.time, p.value])));
    return out;
  }, [indicators]);

  // Builds the chart from the latest props. As an Effect Event it is not a dependency: the effect
  // below re-creates the chart only when the layout (theme, indicator panes, RSI levels) changes.
  const buildChart = useEffectEvent((container: HTMLDivElement) => {
    const chart = createChart(container, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: palette.text,
        fontFamily: "var(--font-geist-sans), ui-sans-serif, system-ui",
        attributionLogo: false,
        panes: { separatorColor: palette.border, separatorHoverColor: palette.crosshair },
      },
      grid: { vertLines: { color: palette.grid }, horzLines: { color: palette.grid } },
      rightPriceScale: { borderColor: palette.border },
      timeScale: { borderColor: palette.border, timeVisible: true, secondsVisible: false, rightOffset: 4 },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: palette.crosshair, labelBackgroundColor: palette.tooltipBg },
        horzLine: { color: palette.crosshair, labelBackgroundColor: palette.tooltipBg },
      },
      localization: { priceFormatter: (p: number) => formatPrice(p) },
    });
    chartRef.current = chart;

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: palette.up,
      downColor: palette.down,
      borderUpColor: palette.up,
      borderDownColor: palette.down,
      wickUpColor: palette.up,
      wickDownColor: palette.down,
      priceLineVisible: true,
    });
    candleRef.current = candleSeries;

    const volumeSeries = chart.addSeries(HistogramSeries, {
      priceScaleId: "volume",
      priceFormat: { type: "volume" },
      lastValueVisible: false,
      priceLineVisible: false,
    });
    chart.priceScale("volume").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    volumeRef.current = volumeSeries;

    const refs = new Map<string, ISeriesApi<"Line"> | ISeriesApi<"Histogram">>();
    for (const spec of specs) {
      const paneIndex = panes.indexOf(spec.pane as (typeof PANE_ORDER)[number]);
      if (spec.style === "histogram") {
        refs.set(
          spec.key,
          chart.addSeries(HistogramSeries, { lastValueVisible: false, priceLineVisible: false, title: "" }, paneIndex),
        );
      } else {
        const line = chart.addSeries(
          LineSeries,
          { color: spec.color, lineWidth: 2, priceLineVisible: false, lastValueVisible: true, crosshairMarkerVisible: false },
          paneIndex,
        );
        if (spec.pane === "rsi" && rsiLevels) {
          for (const [price, title] of [
            [rsiLevels.overbought, "Overbought"],
            [rsiLevels.oversold, "Oversold"],
          ] as const) {
            line.createPriceLine({ price, color: palette.muted, lineStyle: LineStyle.Dashed, lineWidth: 1, axisLabelVisible: true, title });
          }
        }
        refs.set(spec.key, line);
      }
    }
    indicatorRefs.current = refs;
    const allPanes = chart.panes();
    if (allPanes.length > 1) {
      allPanes[0]?.setStretchFactor(3);
      for (const pane of allPanes.slice(1)) pane.setStretchFactor(1.2);
    }
    markersRef.current = createSeriesMarkers(candleSeries, []);
    fittedRef.current = false;

    const onMove = (param: MouseEventParams<Time>) => {
      if (param.time === undefined) {
        setLegend((prev) => ({ ...prev, time: undefined }));
        return;
      }
      const t = param.time as number;
      setLegend({ time: t, values: {}, fills: [] });
    };
    chart.subscribeCrosshairMove(onMove);

    return () => {
      chart.unsubscribeCrosshairMove(onMove);
      markersRef.current?.detach();
      markersRef.current = null;
      chart.remove();
      chartRef.current = null;
      candleRef.current = null;
      volumeRef.current = null;
      indicatorRefs.current = new Map();
    };
  });

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    return buildChart(container);
  }, [layoutKey]);

  // Push data (keeps zoom / scroll position on live updates)
  useEffect(() => {
    const chart = chartRef.current;
    const candleSeries = candleRef.current;
    const volumeSeries = volumeRef.current;
    if (!chart || !candleSeries || !volumeSeries) return;
    const candleData: CandlestickData<Time>[] = candles.map((c) => ({
      time: asTime(c.time),
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }));
    candleSeries.setData(candleData);
    volumeSeries.setData(
      candles.map((c) => ({ time: asTime(c.time), value: c.volume, color: c.close >= c.open ? palette.upVolume : palette.downVolume })),
    );
    for (const spec of specs) {
      const series = indicatorRefs.current.get(spec.key);
      const points = indicators[spec.key] ?? [];
      if (!series) continue;
      if (spec.style === "histogram") {
        (series as ISeriesApi<"Histogram">).setData(
          points.map((p) => ({ time: asTime(p.time), value: p.value, color: p.value >= 0 ? palette.upVolume : palette.downVolume })),
        );
      } else {
        (series as ISeriesApi<"Line">).setData(points.map((p) => ({ time: asTime(p.time), value: p.value })));
      }
    }
    const fillMarkers: SeriesMarker<Time>[] = markers.map((m) => ({
      time: asTime(m.time),
      position: m.side === "buy" ? "belowBar" : "aboveBar",
      shape: m.side === "buy" ? "arrowUp" : "arrowDown",
      color: m.side === "buy" ? palette.up : palette.down,
      text: m.side === "buy" ? "B" : "S",
      id: m.fill_id,
    }));
    const signalMarkers: SeriesMarker<Time>[] = showSignals
      ? signals.map((s) => ({
          time: asTime(s.time),
          position: s.side === "buy" ? "belowBar" : "aboveBar",
          shape: "circle",
          size: 0.6,
          color: palette.warning,
        }))
      : [];
    markersRef.current?.setMarkers(
      [...fillMarkers, ...signalMarkers].sort((a, b) => (a.time as number) - (b.time as number)),
    );
    if (!fittedRef.current && candles.length) {
      chart.timeScale().fitContent();
      fittedRef.current = true;
    }
  }, [candles, indicators, markers, signals, showSignals, specs, palette, layoutKey]);

  const hovered = legend.time !== undefined ? candleByTime.get(legend.time) : candles.at(-1);
  const hoveredTime = hovered?.time;
  const hoveredFills = hoveredTime !== undefined ? (fillsByTime.get(hoveredTime) ?? []) : [];

  return (
    <div className="relative w-full" style={{ height }}>
      <div className="pointer-events-none absolute top-2 left-2 z-10 max-w-[calc(100%-5rem)] space-y-1 rounded-md bg-background/70 px-2 py-1 text-[11px] backdrop-blur-sm">
        {hovered ? (
          <p className="num flex flex-wrap gap-x-2">
            <span className="text-muted-foreground">{new Date(hovered.time * 1000).toISOString().replace("T", " ").slice(0, 16)} UTC</span>
            <span>O {formatPrice(hovered.open)}</span>
            <span>H {formatPrice(hovered.high)}</span>
            <span>L {formatPrice(hovered.low)}</span>
            <span>C {formatPrice(hovered.close)}</span>
          </p>
        ) : null}
        {hoveredTime !== undefined && specs.length ? (
          <p className="num flex flex-wrap gap-x-2">
            {specs.map((s) => {
              const v = valueMaps.get(s.key)?.get(hoveredTime);
              return (
                <span key={s.key} style={{ color: s.color }}>
                  {s.label} {v === undefined ? "—" : v.toFixed(s.pane === "price" ? 2 : 3)}
                </span>
              );
            })}
          </p>
        ) : null}
        {hoveredFills.map((f) => (
          <p key={f.fill_id} className={f.side === "buy" ? "text-positive" : "text-negative"}>
            {f.side.toUpperCase()} {formatQty(f.quantity)} @ {formatPrice(f.price)} (simulated fill)
          </p>
        ))}
      </div>
      <div ref={containerRef} className="h-full w-full" role="img" aria-label={ariaLabel} />
    </div>
  );
}

export default PriceChart;
