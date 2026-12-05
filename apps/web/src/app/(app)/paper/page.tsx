import { LIVE_TRADING_NOTICE } from "@algolab/shared";
import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/common/page-header";
import { LoadingState } from "@/components/common/states";
import { SessionForm } from "@/components/paper/session-form";
import { SessionList } from "@/components/paper/session-list";

export const metadata: Metadata = { title: "Paper Trading" };

export default function PaperPage() {
  return (
    <>
      <PageHeader title="Live Paper Trading" description={LIVE_TRADING_NOTICE} />
      <Suspense fallback={<LoadingState />}>
        <SessionForm />
      </Suspense>
      <SessionList />
    </>
  );
}
