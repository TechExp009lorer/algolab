import type { Metadata } from "next";

import { PageHeader } from "@/components/common/page-header";
import { PortfolioView } from "@/components/portfolio/portfolio-view";

export const metadata: Metadata = { title: "Portfolio" };

export default function PortfolioPage() {
  return (
    <>
      <PageHeader
        title="Virtual portfolio"
        description="Your main virtual account plus capital held by live paper-trading sessions. Backtests use isolated capital and are not included."
      />
      <PortfolioView />
    </>
  );
}
