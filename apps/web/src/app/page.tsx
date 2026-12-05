import {
  ArrowRight,
  BarChart3,
  CandlestickChart,
  Database,
  FlaskConical,
  Gauge,
  LineChart,
  Lock,
  Radio,
  ShieldAlert,
  Waves,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { DISCLAIMER } from "@/components/common/disclaimer";
import { Logo } from "@/components/common/logo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export const metadata: Metadata = { title: "AlgoLab — Algorithmic Trading Simulator" };

const FEATURES = [
  {
    icon: FlaskConical,
    title: "Event-driven backtesting",
    text: "Signals on completed candles, fills at the next candle's open with fees and slippage. No lookahead, reproducible runs.",
  },
  {
    icon: Radio,
    title: "Live paper trading",
    text: "Forward-test strategies on incoming Coinbase or Alpaca data with virtual money, fresh-quote fills and persistent sessions.",
  },
  {
    icon: CandlestickChart,
    title: "Candlestick charts",
    text: "TradingView Lightweight Charts with volume, SMA overlays, RSI and MACD panes and markers for every simulated fill.",
  },
  {
    icon: Gauge,
    title: "Performance analytics",
    text: "Net P&L, win rate, profit factor, Sharpe ratio, max drawdown, exposure and a buy-and-hold benchmark.",
  },
  {
    icon: Database,
    title: "Real & demo market data",
    text: "Coinbase Exchange and Alpaca integrations, CSV import, and clearly labeled synthetic demo data for offline use.",
  },
  {
    icon: Lock,
    title: "Private & secure",
    text: "Argon2id passwords, HttpOnly sessions, CSRF protection and per-user data isolation. API keys stay on the server.",
  },
];

const STRATEGIES = [
  {
    icon: LineChart,
    name: "Moving Average Crossover",
    text: "Buy when the fast SMA (20) crosses above the slow SMA (50); sell when it crosses back below.",
  },
  {
    icon: Waves,
    name: "RSI Mean Reversion",
    text: "Buy when RSI(14) recovers above 30 from oversold; sell when it falls back below 70 from overbought.",
  },
  {
    icon: BarChart3,
    name: "MACD Crossover",
    text: "Buy when the MACD line (12, 26) crosses above its 9-period signal line; sell on the opposite cross.",
  },
];

const STEPS = [
  { title: "Pick a strategy", text: "Read its exact rules and risks in the Strategy Explorer." },
  { title: "Configure", text: "Instrument, interval, dates, virtual capital, allocation, fees and slippage." },
  { title: "Simulate", text: "Run a historical backtest or start a live paper-trading session." },
  { title: "Analyze", text: "Inspect fills on the chart, equity, drawdown, trades and exports." },
];

function HeroIllustration() {
  const candles = [
    [20, 62, 48, 70, 40], [36, 50, 58, 64, 44], [52, 58, 52, 66, 46], [68, 52, 40, 56, 34], [84, 40, 46, 52, 36],
    [100, 46, 34, 50, 28], [116, 34, 28, 40, 22], [132, 28, 36, 42, 24], [148, 36, 30, 40, 26], [164, 30, 22, 34, 16],
    [180, 22, 26, 30, 18], [196, 26, 18, 30, 12],
  ];
  return (
    <svg viewBox="0 0 220 90" className="h-auto w-full" role="img" aria-label="Illustration of a candlestick chart with buy and sell markers">
      {candles.map(([x, open, close, low, high]) => {
        const up = close < open; // y axis inverted
        return (
          <g key={x} className={up ? "text-positive" : "text-negative"}>
            <line x1={x} x2={x} y1={high} y2={low} stroke="currentColor" strokeWidth="1" />
            <rect x={x - 4} y={Math.min(open, close)} width="8" height={Math.max(Math.abs(open - close), 1.5)} fill="currentColor" rx="1" />
          </g>
        );
      })}
      <polyline points="20,58 52,56 84,46 116,34 148,32 196,22" fill="none" className="stroke-primary" strokeWidth="1.5" />
      <path d="M100 78 l4 -6 l4 6 z" className="fill-positive" />
      <path d="M164 8 l4 6 l4 -6 z" className="fill-negative" />
    </svg>
  );
}

export default function LandingPage() {
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-30 border-b bg-background/80 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-4 px-4">
          <Link href="/" aria-label="AlgoLab home">
            <Logo />
          </Link>
          <nav aria-label="Landing" className="ml-auto flex items-center gap-1 text-sm">
            <Button asChild variant="ghost" className="hidden sm:inline-flex">
              <a href="#features">Features</a>
            </Button>
            <Button asChild variant="ghost" className="hidden sm:inline-flex">
              <a href="#strategies">Strategies</a>
            </Button>
            <Button asChild variant="ghost">
              <Link href="/login">Sign in</Link>
            </Button>
            <Button asChild>
              <Link href="/register">Get started</Link>
            </Button>
          </nav>
        </div>
      </header>

      <main>
        <section className="relative overflow-hidden border-b">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-[radial-gradient(50%_60%_at_70%_0%,color-mix(in_oklch,var(--primary)_16%,transparent),transparent)]"
          />
          <div className="relative mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 md:grid-cols-2 md:py-24">
            <div className="space-y-6">
              <Badge variant="outline" className="border-warning/50 text-warning">
                Educational simulator · virtual money only
              </Badge>
              <h1 className="text-4xl font-semibold tracking-tight md:text-5xl">
                Test trading strategies <span className="text-primary">without risking a cent.</span>
              </h1>
              <p className="max-w-xl text-lg text-muted-foreground">
                AlgoLab backtests Moving Average, RSI and MACD strategies on historical data and paper-trades them on live market data,
                with honest execution assumptions and transparent analytics.
              </p>
              <div className="flex flex-wrap gap-3">
                <Button asChild size="lg">
                  <Link href="/register">
                    Create free account <ArrowRight />
                  </Link>
                </Button>
                <Button asChild size="lg" variant="outline">
                  <Link href="/login">Sign in</Link>
                </Button>
              </div>
            </div>
            <Card className="bg-card/70">
              <CardHeader>
                <CardDescription>Illustration</CardDescription>
                <CardTitle className="text-base">Signals → simulated fills → analytics</CardTitle>
              </CardHeader>
              <CardContent>
                <HeroIllustration />
              </CardContent>
            </Card>
          </div>
        </section>

        <section id="features" className="mx-auto max-w-6xl space-y-8 px-4 py-16" aria-labelledby="features-title">
          <div className="space-y-2">
            <h2 id="features-title" className="text-2xl font-semibold tracking-tight">
              Everything you need to study a strategy
            </h2>
            <p className="text-muted-foreground">A complete lab: data, strategies, simulation, accounting and analytics.</p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <Card key={title}>
                <CardHeader>
                  <span className="flex size-10 items-center justify-center rounded-lg bg-primary/15 text-primary">
                    <Icon className="size-5" aria-hidden="true" />
                  </span>
                  <CardTitle className="text-base">{title}</CardTitle>
                  <CardDescription>{text}</CardDescription>
                </CardHeader>
              </Card>
            ))}
          </div>
        </section>

        <section id="strategies" className="border-y bg-muted/20" aria-labelledby="strategies-title">
          <div className="mx-auto max-w-6xl space-y-8 px-4 py-16">
            <div className="space-y-2">
              <h2 id="strategies-title" className="text-2xl font-semibold tracking-tight">
                Three classic strategies, fully explained
              </h2>
              <p className="text-muted-foreground">Configurable parameters, exact entry and exit rules, and an honest list of risks.</p>
            </div>
            <div className="grid gap-4 md:grid-cols-3">
              {STRATEGIES.map(({ icon: Icon, name, text }) => (
                <Card key={name}>
                  <CardHeader>
                    <Icon className="size-6 text-primary" aria-hidden="true" />
                    <CardTitle className="text-base">{name}</CardTitle>
                    <CardDescription>{text}</CardDescription>
                  </CardHeader>
                </Card>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl space-y-8 px-4 py-16" aria-labelledby="how-title">
          <h2 id="how-title" className="text-2xl font-semibold tracking-tight">
            How it works
          </h2>
          <ol className="grid gap-4 md:grid-cols-4">
            {STEPS.map((step, i) => (
              <li key={step.title} className="rounded-xl border p-5">
                <span className="num text-sm font-semibold text-primary">0{i + 1}</span>
                <p className="mt-2 font-medium">{step.title}</p>
                <p className="text-sm text-muted-foreground">{step.text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="mx-auto max-w-6xl px-4 pb-16" aria-labelledby="disclaimer-title">
          <div className="flex gap-3 rounded-xl border border-warning/40 bg-warning/10 p-5">
            <ShieldAlert className="mt-0.5 size-5 shrink-0 text-warning" aria-hidden="true" />
            <div className="space-y-1">
              <h2 id="disclaimer-title" className="font-semibold">
                Educational disclaimer
              </h2>
              <p className="text-sm">{DISCLAIMER}</p>
              <p className="text-sm text-muted-foreground">
                AlgoLab never connects to brokerage accounts, never places real orders and does not handle deposits or withdrawals.
              </p>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-6 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
          <Logo className="text-base" />
          <p>{DISCLAIMER}</p>
        </div>
      </footer>
    </div>
  );
}
