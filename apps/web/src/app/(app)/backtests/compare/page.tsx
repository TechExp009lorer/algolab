import type { Metadata } from "next";
import { Suspense } from "react";

import { CompareView } from "@/components/backtests/compare-view";
import { PageHeader } from "@/components/common/page-header";
import { LoadingState } from "@/components/common/states";

export const metadata: Metadata = { title: "Compare backtests" };

export default function ComparePage() {
  return (
    <>
      <PageHeader title="Strategy comparison" description="Side-by-side performance of saved backtests." />
      <Suspense fallback={<LoadingState />}>
        <CompareView />
      </Suspense>
    </>
  );
}
