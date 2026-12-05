import type { Metadata } from "next";

import { PageHeader } from "@/components/common/page-header";
import { MarketDataView } from "@/components/market-data/market-data-view";

export const metadata: Metadata = { title: "Market Data" };

export default function MarketDataPage() {
  return (
    <>
      <PageHeader
        title="Market data"
        description="Provider status, live quotes, cached and demo datasets, and CSV import. Synthetic data is always labeled."
      />
      <MarketDataView />
    </>
  );
}
