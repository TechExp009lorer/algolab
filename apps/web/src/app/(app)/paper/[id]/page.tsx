import type { Metadata } from "next";
import { Suspense } from "react";

import { LoadingState } from "@/components/common/states";
import { SessionDetail } from "@/components/paper/session-detail";

export const metadata: Metadata = { title: "Paper-trading session" };

export default function PaperSessionPage({ params }: PageProps<"/paper/[id]">) {
  return (
    <Suspense fallback={<LoadingState label="Loading session…" />}>
      {params.then(({ id }) => (
        <SessionDetail id={id} />
      ))}
    </Suspense>
  );
}
