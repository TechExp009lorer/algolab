"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

/**
 * The resolved theme is only known on the client, so everything rendered on the server stays
 * theme-independent (stable label; icons switch via the `dark` CSS class) to avoid hydration mismatches.
 */
export function ThemeToggle({ onChange }: { onChange?: (theme: "dark" | "light") => void }) {
  const { resolvedTheme, setTheme } = useTheme();
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Toggle light/dark theme"
          onClick={() => {
            const next = resolvedTheme === "dark" ? "light" : "dark";
            setTheme(next);
            onChange?.(next);
          }}
        >
          <Sun className="hidden dark:block" />
          <Moon className="dark:hidden" />
        </Button>
      </TooltipTrigger>
      <TooltipContent>Toggle light/dark theme</TooltipContent>
    </Tooltip>
  );
}
