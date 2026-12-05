"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { FlaskConical, Info, Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef } from "react";
import { Controller, type Resolver, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { ErrorState, LoadingState } from "@/components/common/states";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { ApiError, errorMessage } from "@/lib/api";
import { useCreateBacktest, useDatasets, useInstruments, useMe, useSources, useStrategies } from "@/lib/queries";
import { defaultParamValues, type ParamValues, paramsSchema, parseParams } from "@/lib/strategy-params";
import { type Dataset, type Instrument, type Interval, INTERVAL_LABELS, type Strategy } from "@/lib/types";

const HISTORICAL_SOURCES = ["demo", "coinbase", "alpaca", "csv"] as const;
const SOURCE_LABELS: Record<string, string> = {
  demo: "Demo data (synthetic, offline)",
  coinbase: "Coinbase Exchange (real)",
  alpaca: "Alpaca Market Data (real)",
  csv: "My CSV import",
};
type SourceOption = { id: string; intervals: Interval[]; disabled: boolean };

export const TOGGLE_ON = "data-[state=on]:border-primary/60 data-[state=on]:bg-primary/15 data-[state=on]:text-primary";

const LOOKBACK_DAYS: Record<Interval, number> = { "1m": 2, "5m": 7, "15m": 14, "1h": 60, "6h": 365, "1d": 365 };

const baseSchema = z
  .object({
    name: z.string().max(120).optional(),
    asset_class: z.enum(["crypto", "equity"]),
    instrument: z.string().min(1, "Choose an instrument"),
    source: z.string().min(1, "Choose a data source"),
    dataset_id: z.string().optional(),
    interval: z.string().min(1, "Choose a candle interval"),
    strategy_id: z.string().min(1, "Choose a strategy"),
    start_date: z.string().min(1, "Start date is required"),
    end_date: z.string().min(1, "End date is required"),
    starting_capital: z.coerce.number({ error: "Enter an amount" }).min(100, "Minimum $100").max(100_000_000, "Maximum $100,000,000"),
    allocation_pct: z.coerce.number({ error: "Enter a percentage" }).gt(0, "Must be above 0%").max(100, "At most 100%"),
    fee_bps: z.coerce.number({ error: "Enter basis points" }).min(0, "Cannot be negative").max(500, "At most 500 bps"),
    slippage_bps: z.coerce.number({ error: "Enter basis points" }).min(0, "Cannot be negative").max(500, "At most 500 bps"),
    params: z.record(z.string(), z.string()),
  })
  .superRefine((v, ctx) => {
    if (v.start_date && v.end_date && v.end_date < v.start_date) {
      ctx.addIssue({ code: "custom", path: ["end_date"], message: "End date must be on or after the start date" });
    }
    if (v.end_date && v.end_date > isoDate(new Date())) {
      ctx.addIssue({ code: "custom", path: ["end_date"], message: "End date cannot be in the future" });
    }
    if (v.source === "csv" && !v.dataset_id) {
      ctx.addIssue({ code: "custom", path: ["dataset_id"], message: "Choose one of your imported datasets" });
    }
  });

type FormInput = z.input<typeof baseSchema>;
type FormValues = z.output<typeof baseSchema>;

const baseResolver = zodResolver(baseSchema);

function isoDate(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function defaultRange(source: string, interval: Interval, dataset?: Dataset): { start: string; end: string } {
  if ((source === "demo" || source === "csv") && dataset?.first_ts && dataset.last_ts) {
    const last = new Date(dataset.last_ts);
    const first = new Date(dataset.first_ts);
    const span = interval === "1d" ? 730 : 90;
    const start = new Date(Math.max(first.getTime(), last.getTime() - span * 86400_000));
    return { start: isoDate(start), end: isoDate(last) };
  }
  const end = new Date(Date.now() - 86400_000);
  const start = new Date(end.getTime() - LOOKBACK_DAYS[interval] * 86400_000);
  return { start: isoDate(start), end: isoDate(end) };
}

function FieldError({ message }: { message?: string }) {
  return message ? (
    <p role="alert" className="text-xs text-destructive">
      {message}
    </p>
  ) : null;
}

export function BacktestForm() {
  const strategies = useStrategies();
  const instruments = useInstruments();
  const sources = useSources();
  const me = useMe();
  if (strategies.isPending || instruments.isPending || sources.isPending || me.isPending) {
    return <LoadingState label="Loading strategies and instruments…" />;
  }
  if (strategies.isError || instruments.isError || sources.isError || me.isError) {
    return (
      <ErrorState
        error={strategies.error ?? instruments.error ?? sources.error ?? me.error}
        onRetry={() => {
          void strategies.refetch();
          void instruments.refetch();
          void sources.refetch();
        }}
      />
    );
  }
  return (
    <BacktestFormInner
      strategies={strategies.data}
      instruments={instruments.data}
      configuredSources={new Set(sources.data.filter((s) => s.configured).map((s) => s.id))}
      defaults={me.data.settings}
    />
  );
}

function BacktestFormInner({
  strategies,
  instruments,
  configuredSources,
  defaults,
}: {
  strategies: Strategy[];
  instruments: Instrument[];
  configuredSources: Set<string>;
  defaults: { default_starting_capital: string; default_fee_bps: string; default_slippage_bps: string; default_allocation_pct: string };
}) {
  const router = useRouter();
  const search = useSearchParams();
  const create = useCreateBacktest();
  const strategyMap = useMemo(() => new Map(strategies.map((s) => [s.id, s])), [strategies]);

  const initialStrategy = strategyMap.get(search.get("strategy") ?? "") ?? strategies[0];
  const initialInstrument = instruments.find((i) => i.symbol === search.get("instrument")) ?? instruments[0];
  const initialSource = search.get("source") ?? "demo";
  const initialInterval = (search.get("interval") as Interval | null) ?? "1d";

  const resolver: Resolver<FormInput, unknown, FormValues> = async (values, context, options) => {
    const base = await baseResolver(values, context, options);
    const strategy = strategyMap.get(values.strategy_id); // RHF re-reads the resolver every render
    const parsed = paramsSchema(strategy).safeParse(values.params ?? {});
    if (parsed.success) return base;
    const errors: Record<string, unknown> = { ...base.errors };
    const paramErrors: Record<string, { type: string; message: string }> = {};
    for (const issue of parsed.error.issues) {
      const key = String(issue.path[0] ?? "");
      if (key && !paramErrors[key]) paramErrors[key] = { type: "validate", message: issue.message };
    }
    errors.params = paramErrors;
    return { values: {}, errors } as Awaited<ReturnType<Resolver<FormInput, unknown, FormValues>>>;
  };

  const range = defaultRange(initialSource, initialInterval);
  const form = useForm<FormInput, unknown, FormValues>({
    resolver,
    mode: "onTouched",
    defaultValues: {
      name: "",
      asset_class: (initialInstrument?.asset_class as "crypto" | "equity") ?? "crypto",
      instrument: initialInstrument?.symbol ?? "",
      source: initialSource,
      dataset_id: "",
      interval: initialInterval,
      strategy_id: initialStrategy?.id ?? "",
      start_date: range.start,
      end_date: range.end,
      starting_capital: Number(defaults.default_starting_capital),
      allocation_pct: Number(defaults.default_allocation_pct),
      fee_bps: Number(defaults.default_fee_bps),
      slippage_bps: Number(defaults.default_slippage_bps),
      params: defaultParamValues(initialStrategy),
    },
  });
  const { control, register, setValue, formState } = form;
  const errors = formState.errors;
  const [assetClass, symbol, source, interval, strategyId, datasetId] = useWatch({
    control,
    name: ["asset_class", "instrument", "source", "interval", "strategy_id", "dataset_id"],
  });
  const strategy = strategyMap.get(strategyId);
  const instrument = instruments.find((i) => i.symbol === symbol);
  const datasets = useDatasets({ instrument: symbol });

  const sourceOptions = useMemo<SourceOption[]>(() => {
    const available = new Map((instrument?.sources ?? []).map((s) => [s.source_id, s.intervals as Interval[]]));
    const csvDatasets = (datasets.data ?? []).filter((d) => d.source_id === "csv" && d.owned);
    return HISTORICAL_SOURCES.flatMap<SourceOption>((id) => {
      if (id === "csv") {
        return csvDatasets.length ? [{ id, intervals: [...new Set(csvDatasets.map((d) => d.interval as Interval))], disabled: false }] : [];
      }
      const intervals = available.get(id);
      if (!intervals) return [];
      return [{ id, intervals, disabled: !configuredSources.has(id) }];
    });
  }, [instrument, datasets.data, configuredSources]);

  const currentSource = sourceOptions.find((s) => s.id === source);
  const intervalOptions = useMemo(() => currentSource?.intervals ?? [], [currentSource]);
  const csvDatasets = (datasets.data ?? []).filter((d) => d.source_id === "csv" && d.owned && d.interval === interval);
  const demoDataset = (datasets.data ?? []).find((d) => d.source_id === "demo" && d.interval === interval);

  // keep selections consistent when the asset class / instrument / source changes
  useEffect(() => {
    if (instrument && instrument.asset_class !== assetClass) {
      const first = instruments.find((i) => i.asset_class === assetClass);
      if (first) setValue("instrument", first.symbol);
    }
  }, [assetClass, instrument, instruments, setValue]);

  useEffect(() => {
    if (!sourceOptions.length) return;
    if (!currentSource || currentSource.disabled) {
      const fallback = sourceOptions.find((s) => !s.disabled) ?? sourceOptions[0];
      setValue("source", fallback.id);
    }
  }, [sourceOptions, currentSource, setValue]);

  useEffect(() => {
    if (intervalOptions.length && !intervalOptions.includes(interval as Interval)) {
      setValue("interval", intervalOptions.includes("1d") ? "1d" : intervalOptions[0]);
    }
  }, [intervalOptions, interval, setValue]);

  const rangeKey = `${symbol}|${source}|${interval}|${datasetId}|${demoDataset?.id ?? ""}`;
  const lastRangeKey = useRef("");
  useEffect(() => {
    if (lastRangeKey.current === rangeKey) return;
    lastRangeKey.current = rangeKey;
    const dataset = source === "csv" ? csvDatasets.find((d) => d.id === datasetId) : source === "demo" ? demoDataset : undefined;
    if ((source === "demo" && !dataset) || (source === "csv" && !dataset)) return;
    const r = defaultRange(source, interval as Interval, dataset);
    setValue("start_date", r.start);
    setValue("end_date", r.end);
  }, [rangeKey, source, interval, datasetId, csvDatasets, demoDataset, setValue]);

  useEffect(() => {
    if (strategy) setValue("params", defaultParamValues(strategy) as ParamValues);
  }, [strategy, setValue]);

  const onSubmit = form.handleSubmit((values) => {
    const chosen = strategyMap.get(values.strategy_id);
    if (!chosen) return;
    create.mutate(
      {
        name: values.name?.trim() || null,
        strategy_id: values.strategy_id,
        params: parseParams(chosen, values.params),
        instrument: values.instrument,
        source: values.source,
        dataset_id: values.source === "csv" ? values.dataset_id || null : null,
        interval: values.interval as Interval,
        start_date: values.start_date,
        end_date: values.end_date,
        starting_capital: String(values.starting_capital),
        allocation_pct: String(values.allocation_pct),
        fee_bps: String(values.fee_bps),
        slippage_bps: String(values.slippage_bps),
      },
      {
        onSuccess: (res) => {
          toast.success("Backtest submitted", { description: "Running in the background…" });
          router.push(`/backtests/${res.id}`);
        },
        onError: (error) => {
          if (error instanceof ApiError) {
            for (const [field, message] of Object.entries(error.fieldErrors())) {
              if (field in form.getValues()) form.setError(field as keyof FormInput, { message });
            }
          }
        },
      },
    );
  });

  const paramErrors = (errors.params ?? {}) as Record<string, { message?: string } | undefined>;

  return (
    <form onSubmit={onSubmit} noValidate aria-label="Backtest configuration" className="grid gap-6 xl:grid-cols-[1fr_360px]">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Market & data</CardTitle>
            <CardDescription>Choose what to simulate and where the historical candles come from.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-5 md:grid-cols-2">
            <div className="space-y-2 md:col-span-2">
              <Label id="asset-class-label">Asset class</Label>
              <Controller
                control={control}
                name="asset_class"
                render={({ field }) => (
                  <ToggleGroup
                    type="single"
                    variant="outline"
                    value={field.value}
                    onValueChange={(v) => v && field.onChange(v)}
                    aria-labelledby="asset-class-label"
                  >
                    <ToggleGroupItem value="crypto" className={TOGGLE_ON}>
                      Crypto
                    </ToggleGroupItem>
                    <ToggleGroupItem value="equity" className={TOGGLE_ON}>
                      US equities
                    </ToggleGroupItem>
                  </ToggleGroup>
                )}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="instrument">Instrument</Label>
              <Controller
                control={control}
                name="instrument"
                render={({ field }) => (
                  <Select value={field.value} onValueChange={field.onChange}>
                    <SelectTrigger id="instrument" className="w-full">
                      <SelectValue placeholder="Choose an instrument" />
                    </SelectTrigger>
                    <SelectContent>
                      {instruments
                        .filter((i) => i.asset_class === assetClass)
                        .map((i) => (
                          <SelectItem key={i.symbol} value={i.symbol}>
                            {i.symbol} — {i.name}
                          </SelectItem>
                        ))}
                    </SelectContent>
                  </Select>
                )}
              />
              <FieldError message={errors.instrument?.message} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="source">Data source</Label>
              <Controller
                control={control}
                name="source"
                render={({ field }) => (
                  <Select value={field.value} onValueChange={field.onChange}>
                    <SelectTrigger id="source" className="w-full">
                      <SelectValue placeholder="Choose a data source" />
                    </SelectTrigger>
                    <SelectContent>
                      {sourceOptions.map((s) => (
                        <SelectItem key={s.id} value={s.id} disabled={s.disabled}>
                          {SOURCE_LABELS[s.id] ?? s.id}
                          {s.disabled ? " — not configured" : ""}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
              <FieldError message={errors.source?.message} />
            </div>
            {source === "csv" ? (
              <div className="space-y-2 md:col-span-2">
                <Label htmlFor="dataset_id">Imported dataset</Label>
                <Controller
                  control={control}
                  name="dataset_id"
                  render={({ field }) => (
                    <Select value={field.value || undefined} onValueChange={field.onChange}>
                      <SelectTrigger id="dataset_id" className="w-full">
                        <SelectValue placeholder="Choose a dataset" />
                      </SelectTrigger>
                      <SelectContent>
                        {csvDatasets.map((d) => (
                          <SelectItem key={d.id} value={d.id}>
                            {d.label} ({d.candle_count.toLocaleString()} candles)
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  )}
                />
                <FieldError message={errors.dataset_id?.message} />
              </div>
            ) : null}
            <div className="space-y-2">
              <Label htmlFor="interval">Candle interval</Label>
              <Controller
                control={control}
                name="interval"
                render={({ field }) => (
                  <Select value={field.value} onValueChange={field.onChange}>
                    <SelectTrigger id="interval" className="w-full">
                      <SelectValue placeholder="Interval" />
                    </SelectTrigger>
                    <SelectContent>
                      {intervalOptions.map((iv) => (
                        <SelectItem key={iv} value={iv}>
                          {INTERVAL_LABELS[iv]}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
              <FieldError message={errors.interval?.message} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-2">
                <Label htmlFor="start_date">Start date</Label>
                <Input id="start_date" type="date" aria-invalid={!!errors.start_date} {...register("start_date")} />
                <FieldError message={errors.start_date?.message} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="end_date">End date</Label>
                <Input id="end_date" type="date" aria-invalid={!!errors.end_date} {...register("end_date")} />
                <FieldError message={errors.end_date?.message} />
              </div>
            </div>
            {source === "demo" ? (
              <Alert className="md:col-span-2 border-warning/40 bg-warning/5">
                <Info className="text-warning" />
                <AlertTitle className="flex items-center gap-2">
                  <Badge variant="outline" className="border-warning/50 text-warning">
                    DEMO DATA
                  </Badge>
                  Synthetic, deterministic prices
                </AlertTitle>
                <AlertDescription>
                  {demoDataset
                    ? `Coverage ${demoDataset.first_ts?.slice(0, 10)} → ${demoDataset.last_ts?.slice(0, 10)}. Useful offline; not real market prices.`
                    : "Demo data covers the 1 hour and 1 day intervals."}
                </AlertDescription>
              </Alert>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Strategy</CardTitle>
            <CardDescription>
              Parameters are validated here and again on the server.{" "}
              <Link href="/strategies" className="text-primary hover:underline">
                Compare strategies
              </Link>
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-5 md:grid-cols-2">
            <div className="space-y-2 md:col-span-2">
              <Label htmlFor="strategy_id">Trading strategy</Label>
              <Controller
                control={control}
                name="strategy_id"
                render={({ field }) => (
                  <Select value={field.value} onValueChange={field.onChange}>
                    <SelectTrigger id="strategy_id" className="w-full">
                      <SelectValue placeholder="Choose a strategy" />
                    </SelectTrigger>
                    <SelectContent>
                      {strategies.map((s) => (
                        <SelectItem key={s.id} value={s.id}>
                          {s.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
              {strategy ? <p className="text-xs text-muted-foreground">{strategy.description}</p> : null}
            </div>
            {strategy?.parameters.map((p) => (
              <div key={`${strategy.id}-${p.name}`} className="space-y-2">
                <Label htmlFor={`param-${p.name}`}>{p.label}</Label>
                <Input
                  id={`param-${p.name}`}
                  type="number"
                  inputMode="decimal"
                  step={p.step}
                  min={p.minimum ?? undefined}
                  max={p.maximum ?? undefined}
                  aria-invalid={!!paramErrors[p.name]}
                  aria-describedby={`param-${p.name}-help`}
                  {...register(`params.${p.name}` as const)}
                />
                <p id={`param-${p.name}-help`} className="text-xs text-muted-foreground">
                  {p.description} Range {p.minimum}–{p.maximum}, default {p.default}.
                </p>
                <FieldError message={paramErrors[p.name]?.message} />
              </div>
            ))}
            {strategy?.constraints.map((c) => (
              <p key={c.message} className="text-xs text-muted-foreground md:col-span-2">
                Constraint: {c.message}
              </p>
            ))}
          </CardContent>
        </Card>
      </div>

      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Capital & costs</CardTitle>
            <CardDescription>Virtual money only. Costs are applied to every simulated fill.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="starting_capital">Starting capital (USD)</Label>
              <Input id="starting_capital" type="number" step="100" min={100} aria-invalid={!!errors.starting_capital} {...register("starting_capital")} />
              <FieldError message={errors.starting_capital?.message} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="allocation_pct">Order allocation (% of cash per buy)</Label>
              <Input id="allocation_pct" type="number" step="1" min={1} max={100} aria-invalid={!!errors.allocation_pct} {...register("allocation_pct")} />
              <FieldError message={errors.allocation_pct?.message} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-2">
                <Label htmlFor="fee_bps">Fees (bps)</Label>
                <Input id="fee_bps" type="number" step="0.5" min={0} aria-invalid={!!errors.fee_bps} {...register("fee_bps")} />
                <FieldError message={errors.fee_bps?.message} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="slippage_bps">Slippage (bps)</Label>
                <Input id="slippage_bps" type="number" step="0.5" min={0} aria-invalid={!!errors.slippage_bps} {...register("slippage_bps")} />
                <FieldError message={errors.slippage_bps?.message} />
              </div>
            </div>
            <p className="text-xs text-muted-foreground">1 bps = 0.01%. A 10 bps fee on a $10,000 fill costs $10.</p>
            <Separator />
            <div className="space-y-2">
              <Label htmlFor="name">Run name (optional)</Label>
              <Input id="name" placeholder="e.g. BTC trend test" maxLength={120} {...register("name")} />
            </div>
            {create.isError ? (
              <Alert variant="destructive">
                <AlertDescription>{errorMessage(create.error)}</AlertDescription>
              </Alert>
            ) : null}
            <Button type="submit" size="lg" className="w-full" disabled={create.isPending}>
              {create.isPending ? <Loader2 className="animate-spin" /> : <FlaskConical />}
              Run backtest
            </Button>
          </CardContent>
        </Card>
        <Card className="bg-muted/30">
          <CardContent className="space-y-2 text-xs text-muted-foreground">
            <p className="font-medium text-foreground">Execution assumptions</p>
            <ul className="list-disc space-y-1 pl-4">
              <li>Signals are evaluated on completed candles only.</li>
              <li>Market orders fill at the next candle&apos;s open, with adverse slippage and fees.</li>
              <li>Long-only: no leverage, shorting or borrowing; one position at a time.</li>
              <li>A signal on the final candle is never filled; an open position at the end is reported, not closed.</li>
            </ul>
          </CardContent>
        </Card>
      </div>
    </form>
  );
}
