import { DISCLAIMER } from "@algolab/shared";
import { ShieldAlert } from "lucide-react";

import { cn } from "@/lib/utils";

export { DISCLAIMER };

export function DisclaimerBanner({ className }: { className?: string }) {
  return (
    <div
      role="note"
      className={cn(
        "flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-xs text-foreground/90",
        className,
      )}
    >
      <ShieldAlert className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
      <p>{DISCLAIMER}</p>
    </div>
  );
}

export function DisclaimerFootnote({ className }: { className?: string }) {
  return <p className={cn("text-xs text-muted-foreground", className)}>{DISCLAIMER}</p>;
}
