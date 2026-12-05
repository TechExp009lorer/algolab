import type { Metadata } from "next";

import { BacktestList } from "@/components/backtests/backtest-list";
import { PageHeader } from "@/components/common/page-header";

export const metadata: Metadata = { title: "Backtests" };

export default function BacktestsPage() {
  return (
    <>
      <PageHeader title="Backtests" description="Saved historical simulations. Select two or more completed runs to compare them." />
      <BacktestList />
    </>
  );
}
