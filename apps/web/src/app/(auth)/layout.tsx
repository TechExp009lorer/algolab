import Link from "next/link";

import { DisclaimerBanner } from "@/components/common/disclaimer";
import { Logo } from "@/components/common/logo";

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center px-4 py-10">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(60%_40%_at_50%_0%,color-mix(in_oklch,var(--primary)_14%,transparent),transparent)]"
      />
      <Link href="/" className="mb-8" aria-label="AlgoLab home">
        <Logo className="text-xl" />
      </Link>
      <div className="w-full max-w-md space-y-4">
        {children}
        <DisclaimerBanner />
      </div>
    </div>
  );
}
