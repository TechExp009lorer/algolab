"use client";

import { LogOut, Menu, Settings as SettingsIcon } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { type ReactNode, Suspense, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { DisclaimerFootnote } from "@/components/common/disclaimer";
import { Logo } from "@/components/common/logo";
import { isActive, NAV_ITEMS } from "@/components/layout/nav";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError } from "@/lib/api";
import { useLogout, useMe, useUpdateSettings } from "@/lib/queries";
import { cn } from "@/lib/utils";

const linkClass = (active: boolean) =>
  cn(
    "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring",
    active
      ? "bg-sidebar-accent text-sidebar-accent-foreground"
      : "text-sidebar-foreground/75 hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground",
  );

function StaticNavLinks({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Main" className="flex flex-col gap-0.5">
      {NAV_ITEMS.map(({ href, label, icon: Icon }) => (
        <Link key={href} href={href} onClick={onNavigate} className={linkClass(false)}>
          <Icon className="size-4" aria-hidden="true" />
          {label}
        </Link>
      ))}
    </nav>
  );
}

/** Reads the URL (active item), so it renders inside <Suspense> with a static fallback. */
function ActiveNavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Main" className="flex flex-col gap-0.5">
      {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
        const active = isActive(pathname, href);
        return (
          <Link key={href} href={href} onClick={onNavigate} aria-current={active ? "page" : undefined} className={linkClass(active)}>
            <Icon className={cn("size-4", active && "text-sidebar-primary")} aria-hidden="true" />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <Suspense fallback={<StaticNavLinks onNavigate={onNavigate} />}>
      <ActiveNavLinks onNavigate={onNavigate} />
    </Suspense>
  );
}

/** Sends users with an expired session back to /login (the proxy only checks cookie presence). */
function AuthRedirect({ unauthorized }: { unauthorized: boolean }) {
  const router = useRouter();
  const pathname = usePathname();
  useEffect(() => {
    if (unauthorized) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [unauthorized, router, pathname]);
  return null;
}

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");
}

function UserMenu() {
  const router = useRouter();
  const me = useMe();
  const logout = useLogout();
  if (!me.data) return <Skeleton className="h-8 w-28 rounded-lg" aria-label="Loading account" />;
  const user = me.data.user;
  const signOut = () =>
    logout.mutate(undefined, {
      onSettled: () => {
        toast.success("Signed out");
        router.replace("/login");
      },
    });
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" className="gap-2 px-2" aria-label="Account menu">
          <Avatar className="size-7">
            <AvatarFallback className="bg-primary/20 text-xs text-primary">{initials(user.display_name)}</AvatarFallback>
          </Avatar>
          <span className="hidden max-w-36 truncate text-sm sm:inline">{user.display_name}</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <DropdownMenuLabel className="font-normal">
          <p className="text-sm font-medium">{user.display_name}</p>
          <p className="truncate text-xs text-muted-foreground">{user.email}</p>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href="/settings">
            <SettingsIcon /> Settings
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={signOut} disabled={logout.isPending}>
          <LogOut /> Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const me = useMe();
  const updateSettings = useUpdateSettings();
  const { setTheme } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);
  const themeSynced = useRef(false);
  const unauthorized = me.error instanceof ApiError && me.error.status === 401;

  // apply the server-side theme preference once per load
  useEffect(() => {
    const theme = me.data?.settings.theme;
    if (theme && !themeSynced.current) {
      themeSynced.current = true;
      setTheme(theme);
    }
  }, [me.data?.settings.theme, setTheme]);

  return (
    <div className="flex min-h-screen">
      <Suspense fallback={null}>
        <AuthRedirect unauthorized={unauthorized} />
      </Suspense>
      <a href="#main" className="sr-only z-50 rounded bg-primary px-3 py-2 text-primary-foreground focus:not-sr-only focus:absolute focus:top-2 focus:left-2">
        Skip to content
      </a>
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-sidebar-border bg-sidebar px-3 py-4 lg:flex">
        <Link href="/dashboard" className="mb-6 px-2" aria-label="AlgoLab dashboard">
          <Logo />
        </Link>
        <NavLinks />
        <div className="mt-auto space-y-3 px-2">
          <Badge variant="outline" className="border-warning/40 text-warning">
            Simulation only · virtual money
          </Badge>
          <DisclaimerFootnote className="leading-relaxed" />
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-2 border-b bg-background/85 px-4 backdrop-blur supports-[backdrop-filter]:bg-background/70 lg:px-6">
          <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
            <SheetTrigger asChild>
              <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Open navigation">
                <Menu />
              </Button>
            </SheetTrigger>
            <SheetContent side="left" className="w-72 bg-sidebar p-4">
              <SheetHeader className="p-0 pb-4">
                <SheetTitle>
                  <Logo />
                </SheetTitle>
                <SheetDescription className="sr-only">Main navigation</SheetDescription>
              </SheetHeader>
              <NavLinks onNavigate={() => setMobileOpen(false)} />
              <DisclaimerFootnote className="mt-6" />
            </SheetContent>
          </Sheet>
          <Link href="/dashboard" className="lg:hidden" aria-label="AlgoLab dashboard">
            <Logo />
          </Link>
          <div className="ml-auto flex items-center gap-1">
            <ThemeToggle onChange={(theme) => me.data && updateSettings.mutate({ theme })} />
            <UserMenu />
          </div>
        </header>
        <main id="main" className="mx-auto w-full max-w-[1400px] flex-1 space-y-6 px-4 py-6 lg:px-6">
          {me.isError && !unauthorized ? (
            <Alert variant="destructive">
              <AlertDescription>
                Could not reach the AlgoLab API ({me.error.message}).{" "}
                <button type="button" className="underline" onClick={() => void me.refetch()}>
                  Retry
                </button>
              </AlertDescription>
            </Alert>
          ) : null}
          {children}
        </main>
      </div>
    </div>
  );
}
