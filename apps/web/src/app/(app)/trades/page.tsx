import type { Metadata } from "next";

import { PageHeader } from "@/components/common/page-header";
import { TradeHistory } from "@/components/trades/trade-history";

export const metadata: Metadata = { title: "Trade History" };

export default function TradesPage() {
  return (
    <>
      <PageHeader
        title="Trade history"
        description="Every executed simulated fill across your backtests and paper-trading sessions. Search, filter, sort and export."
      />
      <TradeHistory />
    </>
  );
}
