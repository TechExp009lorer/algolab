"use client";

import { CircleCheck, CircleSlash, CircleX, Loader2, RefreshCw, Trash2, Upload } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { EmptyState, ErrorState, SkeletonRows } from "@/components/common/states";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, errorMessage } from "@/lib/api";
import { formatDate, formatPrice, formatRelative } from "@/lib/format";
import { useDatasets, useDeleteDataset, useImportCsv, useInstruments, useSources } from "@/lib/queries";
import { type CsvImport, type DataSource, type Interval, INTERVAL_LABELS, type Quote } from "@/lib/types";
import { cn } from "@/lib/utils";

const STATE_ICON = { ok: CircleCheck, down: CircleX, not_configured: CircleSlash } as const;

export function MarketDataView() {
  return (
    <div className="space-y-6">
      <ProviderCards />
      <div className="grid gap-6 xl:grid-cols-2">
        <QuoteChecker />
        <CsvImportCard />
      </div>
      <DatasetsTable />
    </div>
  );
}

function ProviderCards() {
  const sources = useSources();
  if (sources.isPending) return <SkeletonRows rows={2} />;
  if (sources.isError) return <ErrorState error={sources.error} onRetry={() => void sources.refetch()} />;
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      {sources.data.map((s) => (
        <ProviderCard key={s.id} source={s} />
      ))}
    </div>
  );
}

function ProviderCard({ source: s }: { source: DataSource }) {
  const state = !s.configured ? "not_configured" : (s.status?.state ?? "unknown");
  const Icon = STATE_ICON[state as keyof typeof STATE_ICON] ?? CircleCheck;
  return (
    <Card data-testid={`provider-${s.id}`}>
      <CardHeader>
        <CardTitle className="flex items-center justify-between gap-2 text-base">
          {s.name}
          <Icon
            className={cn("size-5", state === "ok" ? "text-positive" : state === "down" ? "text-negative" : "text-muted-foreground")}
            aria-label={state.replace("_", " ")}
          />
        </CardTitle>
        <CardDescription>{s.description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2 text-xs">
        <div className="flex flex-wrap gap-1.5">
          {s.is_synthetic ? (
            <Badge variant="outline" className="border-warning/50 text-warning">
              SYNTHETIC
            </Badge>
          ) : (
            <Badge variant="outline">REAL DATA</Badge>
          )}
          {s.supports_historical ? <Badge variant="secondary">Historical</Badge> : null}
          {s.supports_live ? <Badge variant="secondary">Live</Badge> : null}
          {s.requires_credentials ? <Badge variant="secondary">API keys</Badge> : null}
        </div>
        <p className="text-muted-foreground">{s.data_notice}</p>
        <p>
          Intervals: <span className="num">{s.intervals.join(", ")}</span>
        </p>
        <p className={cn(state === "ok" ? "text-positive" : state === "down" ? "text-negative" : "text-muted-foreground")}>
          {!s.configured
            ? "Not configured: set the API key environment variables on the server."
            : s.status
              ? `${s.status.message}${s.status.latency_ms !== null ? ` (${Math.round(s.status.latency_ms)} ms)` : ""} · checked ${formatRelative(s.status.checked_at)}`
              : "Status unknown"}
        </p>
      </CardContent>
    </Card>
  );
}

function QuoteChecker() {
  const instruments = useInstruments();
  const sources = useSources();
  const [symbol, setSymbol] = useState("BTC-USD");
  const [source, setSource] = useState("coinbase");
  const [quote, setQuote] = useState<Quote | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const instrument = instruments.data?.find((i) => i.symbol === symbol);
  const liveSources = (sources.data ?? []).filter(
    (s) => s.supports_live && instrument?.sources?.some((x) => x.source_id === s.id && x.live),
  );
  const check = async () => {
    setLoading(true);
    setError(null);
    try {
      setQuote(await api<Quote>("/market-data/quote", { query: { instrument: symbol, source } }));
    } catch (e) {
      setQuote(null);
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  };
  return (
    <Card>
      <CardHeader>
        <CardTitle>Latest quote</CardTitle>
        <CardDescription>Check what a live provider returns right now, including feed and freshness.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
          <Select
            value={symbol}
            onValueChange={(v) => {
              setSymbol(v);
              setQuote(null);
            }}
          >
            <SelectTrigger aria-label="Instrument" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {(instruments.data ?? []).map((i) => (
                <SelectItem key={i.symbol} value={i.symbol}>
                  {i.symbol}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select value={source} onValueChange={setSource}>
            <SelectTrigger aria-label="Live provider" className="w-full">
              <SelectValue placeholder="Provider" />
            </SelectTrigger>
            <SelectContent>
              {liveSources.map((s) => (
                <SelectItem key={s.id} value={s.id} disabled={!s.configured}>
                  {s.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Button onClick={check} disabled={loading || !liveSources.some((s) => s.id === source)}>
            {loading ? <Loader2 className="animate-spin" /> : <RefreshCw />} Get quote
          </Button>
        </div>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        {quote ? (
          <div className="grid grid-cols-3 gap-3 rounded-lg border p-4 text-sm" data-testid="quote-result">
            <div>
              <p className="text-xs text-muted-foreground">Bid</p>
              <p className="num font-semibold text-negative">{formatPrice(quote.bid)}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Ask</p>
              <p className="num font-semibold text-positive">{formatPrice(quote.ask)}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Last</p>
              <p className="num font-semibold">{formatPrice(quote.last)}</p>
            </div>
            <p className="col-span-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <Badge variant="outline" className={quote.freshness === "fresh" ? "border-positive/50 text-positive" : "border-warning/50 text-warning"}>
                {quote.freshness.toUpperCase()}
              </Badge>
              {quote.notice} · feed {quote.feed} · {Math.round(quote.age_seconds)}s old
            </p>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

function CsvImportCard() {
  const instruments = useInstruments();
  const importCsv = useImportCsv();
  const [file, setFile] = useState<File | null>(null);
  const [symbol, setSymbol] = useState("AAPL");
  const [interval, setInterval] = useState<Interval>("1d");
  const [label, setLabel] = useState("");
  const [result, setResult] = useState<CsvImport | null>(null);
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    const form = new FormData();
    form.set("file", file);
    form.set("instrument", symbol);
    form.set("interval", interval);
    form.set("label", label);
    importCsv.mutate(form, {
      onSuccess: (res) => {
        setResult(res);
        toast.success(`Imported ${res.dataset.candle_count.toLocaleString()} candles`);
      },
    });
  };
  const report = result?.report as
    | { received?: number; accepted?: number; duplicates_removed?: number; rejected_count?: number; gap_count?: number; total_missing_candles?: number; rejected?: { reason: string }[]; volume_provided?: boolean }
    | undefined;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Import CSV</CardTitle>
        <CardDescription>
          Columns: <code>timestamp, open, high, low, close[, volume]</code>. ISO-8601 dates or Unix seconds; naive times are UTC. Max 10 MB. Imported
          data is private to you.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2" aria-label="Import CSV market data">
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="csv-file">CSV file</Label>
            <Input id="csv-file" type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="csv-instrument">Instrument</Label>
            <Select value={symbol} onValueChange={setSymbol}>
              <SelectTrigger id="csv-instrument" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {(instruments.data ?? []).map((i) => (
                  <SelectItem key={i.symbol} value={i.symbol}>
                    {i.symbol}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="csv-interval">Candle interval</Label>
            <Select value={interval} onValueChange={(v) => setInterval(v as Interval)}>
              <SelectTrigger id="csv-interval" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {(Object.keys(INTERVAL_LABELS) as Interval[]).map((iv) => (
                  <SelectItem key={iv} value={iv}>
                    {INTERVAL_LABELS[iv]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="csv-label">Label (optional)</Label>
            <Input id="csv-label" maxLength={200} value={label} onChange={(e) => setLabel(e.target.value)} placeholder="e.g. AAPL daily 2020-2024" />
          </div>
          <Button type="submit" disabled={!file || importCsv.isPending} className="sm:col-span-2">
            {importCsv.isPending ? <Loader2 className="animate-spin" /> : <Upload />} Import
          </Button>
          {importCsv.isError ? (
            <Alert variant="destructive" className="sm:col-span-2">
              <AlertDescription>{errorMessage(importCsv.error)}</AlertDescription>
            </Alert>
          ) : null}
          {result && report ? (
            <Alert className="sm:col-span-2" data-testid="csv-report">
              <AlertTitle>Import report — {result.dataset.label}</AlertTitle>
              <AlertDescription className="space-y-1 text-xs">
                <p>
                  {report.accepted} of {report.received} rows accepted · {report.duplicates_removed ?? 0} duplicates removed ·{" "}
                  {report.rejected_count ?? 0} rejected · {report.gap_count ?? 0} gaps ({report.total_missing_candles ?? 0} missing candles, not filled)
                  {report.volume_provided === false ? " · no volume column (stored as 0)" : ""}
                </p>
                {report.rejected?.slice(0, 5).map((r, i) => (
                  <p key={i} className="text-warning">
                    {r.reason}
                  </p>
                ))}
              </AlertDescription>
            </Alert>
          ) : null}
        </form>
      </CardContent>
    </Card>
  );
}

function DatasetsTable() {
  const datasets = useDatasets();
  const remove = useDeleteDataset();
  return (
    <Card className="py-0">
      <CardHeader className="pt-6">
        <CardTitle>Datasets</CardTitle>
        <CardDescription>Demo fixtures, cached provider data and your CSV imports. Gaps are reported, never filled.</CardDescription>
      </CardHeader>
      <CardContent className="p-0 pb-2">
        {datasets.isPending ? (
          <SkeletonRows rows={6} className="px-6" />
        ) : datasets.isError ? (
          <ErrorState error={datasets.error} className="m-6" />
        ) : datasets.data.length === 0 ? (
          <EmptyState title="No datasets" className="m-6" />
        ) : (
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="pl-6">Dataset</TableHead>
                  <TableHead>Instrument</TableHead>
                  <TableHead>Interval</TableHead>
                  <TableHead>Source</TableHead>
                  <TableHead className="text-right">Candles</TableHead>
                  <TableHead>Coverage (UTC)</TableHead>
                  <TableHead className="pr-6">
                    <span className="sr-only">Actions</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {datasets.data.map((d) => (
                  <TableRow key={d.id}>
                    <TableCell className="max-w-80 pl-6">
                      <span className="block truncate">{d.label}</span>
                      {d.is_demo ? (
                        <Badge variant="outline" className="h-4 border-warning/50 px-1 text-[10px] text-warning">
                          DEMO DATA
                        </Badge>
                      ) : null}
                    </TableCell>
                    <TableCell>{d.instrument}</TableCell>
                    <TableCell>{d.interval}</TableCell>
                    <TableCell className="text-xs text-muted-foreground">{d.kind.replace("_", " ")}</TableCell>
                    <TableCell className="num text-right">{d.candle_count.toLocaleString()}</TableCell>
                    <TableCell className="num text-xs whitespace-nowrap">
                      {formatDate(d.first_ts)} → {formatDate(d.last_ts)}
                    </TableCell>
                    <TableCell className="pr-6 text-right">
                      {d.owned ? (
                        <Button
                          variant="ghost"
                          size="icon"
                          aria-label={`Delete dataset ${d.label}`}
                          disabled={remove.isPending}
                          onClick={() =>
                            remove.mutate(d.id, {
                              onSuccess: () => toast.success("Dataset deleted"),
                              onError: (e) => toast.error(errorMessage(e)),
                            })
                          }
                        >
                          <Trash2 />
                        </Button>
                      ) : null}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
