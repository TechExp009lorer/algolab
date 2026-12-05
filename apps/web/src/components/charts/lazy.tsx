"use client";

/** Heavy chart libraries are code-split and loaded only on the client when a chart is rendered. */
import dynamic from "next/dynamic";

import { Skeleton } from "@/components/ui/skeleton";

const chartFallback = (height: number) => {
  function ChartSkeleton() {
    return <Skeleton className="w-full rounded-lg" style={{ height }} />;
  }
  return ChartSkeleton;
};

export const LazyPriceChart = dynamic(() => import("@/components/charts/price-chart"), {
  ssr: false,
  loading: chartFallback(460),
});

export const LazyEquityChart = dynamic(() => import("@/components/charts/analytics-charts").then((m) => m.EquityChart), {
  ssr: false,
  loading: chartFallback(300),
});

export const LazyDrawdownChart = dynamic(
  () => import("@/components/charts/analytics-charts").then((m) => m.DrawdownChart),
  { ssr: false, loading: chartFallback(180) },
);

export const LazyReturnsChart = dynamic(() => import("@/components/charts/analytics-charts").then((m) => m.ReturnsChart), {
  ssr: false,
  loading: chartFallback(300),
});

export const LazyTradeDistributionChart = dynamic(
  () => import("@/components/charts/analytics-charts").then((m) => m.TradeDistributionChart),
  { ssr: false, loading: chartFallback(220) },
);

export const LazyAllocationChart = dynamic(
  () => import("@/components/charts/analytics-charts").then((m) => m.AllocationChart),
  { ssr: false, loading: chartFallback(220) },
);

export const LazyValueChart = dynamic(() => import("@/components/charts/analytics-charts").then((m) => m.ValueChart), {
  ssr: false,
  loading: chartFallback(260),
});
