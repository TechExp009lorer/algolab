import type { Metadata } from "next";

import { PageHeader } from "@/components/common/page-header";
import { StrategyExplorer } from "@/components/strategies/strategy-explorer";

export const metadata: Metadata = { title: "Strategy Explorer" };

export default function StrategiesPage() {
  return (
    <>
      <PageHeader
        title="Strategy Explorer"
        description="Exact rules, indicators, parameters and limitations of each strategy. The same code drives backtests and live paper trading."
      />
      <StrategyExplorer />
    </>
  );
}
