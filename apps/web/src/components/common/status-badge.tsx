import { Badge } from "@/components/ui/badge";
import { titleCase } from "@/lib/format";
import { cn } from "@/lib/utils";

const STYLES: Record<string, string> = {
  // backtests
  queued: "bg-info/15 text-info border-info/30",
  running: "bg-primary/15 text-primary border-primary/30",
  completed: "bg-positive/15 text-positive border-positive/30",
  failed: "bg-negative/15 text-negative border-negative/30",
  cancelled: "bg-muted text-muted-foreground border-border",
  // paper sessions
  created: "bg-muted text-muted-foreground border-border",
  initializing: "bg-info/15 text-info border-info/30",
  paused: "bg-warning/15 text-warning border-warning/30",
  stopped: "bg-muted text-muted-foreground border-border",
  error: "bg-negative/15 text-negative border-negative/30",
  // data freshness
  fresh: "bg-positive/15 text-positive border-positive/30",
  stale: "bg-warning/15 text-warning border-warning/30",
  market_closed: "bg-muted text-muted-foreground border-border",
  provider_error: "bg-negative/15 text-negative border-negative/30",
  unknown: "bg-muted text-muted-foreground border-border",
  // orders
  pending: "bg-info/15 text-info border-info/30",
  filled: "bg-positive/15 text-positive border-positive/30",
  rejected: "bg-negative/15 text-negative border-negative/30",
  expired: "bg-warning/15 text-warning border-warning/30",
};

const PULSING = new Set(["running", "initializing", "queued"]);

export function StatusBadge({ status, label, className }: { status: string; label?: string; className?: string }) {
  return (
    <Badge variant="outline" className={cn("gap-1.5 font-medium", STYLES[status] ?? STYLES.unknown, className)}>
      {PULSING.has(status) ? <span className="size-1.5 animate-pulse rounded-full bg-current" aria-hidden="true" /> : null}
      {label ?? titleCase(status)}
    </Badge>
  );
}
