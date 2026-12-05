import type { Metadata } from "next";
import { Suspense } from "react";

import { BacktestResults } from "@/components/backtests/backtest-results";
import { LoadingState } from "@/components/common/states";

export const metadata: Metadata = { title: "Backtest results" };

export default function BacktestPage({ params }: PageProps<"/backtests/[id]">) {
  return (
    <Suspense fallback={<LoadingState label="Loading backtest…" />}>
      {params.then(({ id }) => (
        <BacktestResults id={id} />
      ))}
    </Suspense>
  );
}
