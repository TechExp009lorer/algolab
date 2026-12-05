import {
  Database,
  FlaskConical,
  History,
  LayoutDashboard,
  Lightbulb,
  type LucideIcon,
  Radio,
  Settings,
  Wallet,
} from "lucide-react";

export type NavItem = { href: string; label: string; icon: LucideIcon; description: string };

export const NAV_ITEMS: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard, description: "Portfolio overview" },
  { href: "/strategies", label: "Strategies", icon: Lightbulb, description: "Explore strategy rules" },
  { href: "/backtests", label: "Backtests", icon: FlaskConical, description: "Historical simulations" },
  { href: "/paper", label: "Paper Trading", icon: Radio, description: "Live forward testing" },
  { href: "/portfolio", label: "Portfolio", icon: Wallet, description: "Positions and ledger" },
  { href: "/trades", label: "Trade History", icon: History, description: "All executed trades" },
  { href: "/market-data", label: "Market Data", icon: Database, description: "Providers and datasets" },
  { href: "/settings", label: "Settings", icon: Settings, description: "Profile and defaults" },
];

export function isActive(pathname: string, href: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}
