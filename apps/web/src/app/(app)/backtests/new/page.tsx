import type { Metadata } from "next";
import { Suspense } from "react";

import { BacktestForm } from "@/components/backtests/backtest-form";
import { PageHeader } from "@/components/common/page-header";
import { LoadingState } from "@/components/common/states";

export const metadata: Metadata = { title: "Backtesting Studio" };

export default function NewBacktestPage() {
  return (
    <>
      <PageHeader
        title="Backtesting Studio"
        description="Configure a historical simulation. Runs execute in the background and are saved automatically."
      />
      <Suspense fallback={<LoadingState />}>
        <BacktestForm />
      </Suspense>
    </>
  );
}
