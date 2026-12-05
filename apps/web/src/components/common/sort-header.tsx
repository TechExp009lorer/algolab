"use client";

import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import type { ReactNode } from "react";

import { TableHead } from "@/components/ui/table";
import { cn } from "@/lib/utils";

export type SortState = { sort: string; order: "asc" | "desc" };

/** Keyboard-accessible sortable column header (server-side sorting). */
export function SortHeader({
  column,
  state,
  onSort,
  children,
  className,
  align = "left",
}: {
  column: string;
  state: SortState;
  onSort: (next: SortState) => void;
  children: ReactNode;
  className?: string;
  align?: "left" | "right";
}) {
  const active = state.sort === column;
  const Icon = !active ? ArrowUpDown : state.order === "asc" ? ArrowUp : ArrowDown;
  return (
    <TableHead
      className={cn(align === "right" && "text-right", className)}
      aria-sort={active ? (state.order === "asc" ? "ascending" : "descending") : "none"}
    >
      <button
        type="button"
        className={cn(
          "inline-flex items-center gap-1 rounded-sm hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
          active && "text-foreground",
          align === "right" && "flex-row-reverse",
        )}
        onClick={() => onSort({ sort: column, order: active && state.order === "desc" ? "asc" : "desc" })}
      >
        {children}
        <Icon className="size-3.5" aria-hidden="true" />
      </button>
    </TableHead>
  );
}
