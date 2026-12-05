"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function Pagination({
  page,
  pages,
  total,
  onPageChange,
  className,
  label = "results",
}: {
  page: number;
  pages: number;
  total: number;
  onPageChange: (page: number) => void;
  className?: string;
  label?: string;
}) {
  return (
    <nav aria-label="Pagination" className={cn("flex items-center justify-between gap-2 text-sm", className)}>
      <p className="text-muted-foreground">
        {total.toLocaleString()} {label} · page {page} of {Math.max(pages, 1)}
      </p>
      <div className="flex items-center gap-1">
        <Button variant="outline" size="sm" onClick={() => onPageChange(page - 1)} disabled={page <= 1} aria-label="Previous page">
          <ChevronLeft /> Prev
        </Button>
        <Button variant="outline" size="sm" onClick={() => onPageChange(page + 1)} disabled={page >= pages} aria-label="Next page">
          Next <ChevronRight />
        </Button>
      </div>
    </nav>
  );
}
