"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2, Radio } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo } from "react";
import { Controller, type Resolver, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { TOGGLE_ON } from "@/components/backtests/backtest-form";
import { ErrorState, LoadingState } from "@/components/common/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { api, ApiError, errorMessage } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { useCreateSession, useInstruments, useMe, usePortfolioSummary, useSources, useStrategies } from "@/lib/queries";
import { defaultParamValues, paramsSchema, parseParams } from "@/lib/strategy-params";
import { type DataSource, type Instrument, type Interval, INTERVAL_LABELS, type Strategy } from "@/lib/types";

const LIVE_INTERVALS: Interval[] = ["1m", "5m", "15m", "1h", "1d"];

const schema = z.object({
  name: z.string().max(120).optional(),
  asset_class: z.enum(["crypto", "equity"]),
  instrument: z.string().min(1, "Choose an instrument"),
  source: z.string().min(1, "Choose a live data provider"),
  interval: z.string().min(1, "Choose an interval"),
  strategy_id: z.string().min(1, "Choose a strategy"),
  starting_capital: z.coerce.number({ error: "Enter an amount" }).min(100, "Minimum $100").max(10_000_000, "Maximum $10,000,000"),
  allocation_pct: z.coerce.number({ error: "Enter a percentage" }).gt(0, "Must be above 0%").max(100, "At most 100%"),
  fee_bps: z.coerce.number({ error: "Enter basis points" }).min(0).max(500),
  slippage_bps: z.coerce.number({ error: "Enter basis points" }).min(0).max(500),
  start_now: z.boolean(),
  params: z.record(z.string(), z.string()),
});
type FormInput = z.input<typeof schema>;
type FormValues = z.output<typeof schema>;
const baseResolver = zodResolver(schema);

function FieldError({ message }: { message?: string }) {
  return message ? (
    <p role="alert" className="text-xs text-destructive">
      {message}
    </p>
  ) : null;
}

export function SessionForm() {
  const strategies = useStrategies();
  const instruments = useInstruments();
  const sources = useSources();
  const me = useMe();
  const summary = usePortfolioSummary();
  if (strategies.isPending || instruments.isPending || sources.isPending || me.isPending) return <LoadingState />;
  if (strategies.isError || instruments.isError || sources.isError || me.isError) {
    return <ErrorState error={strategies.error ?? instruments.error ?? sources.error ?? me.error} />;
  }
  return (
    <SessionFormInner
      strategies={strategies.data}
      instruments={instruments.data}
      sources={sources.data}
      availableCash={summary.data?.available_cash}
      defaults={me.data.settings}
    />
  );
}

function SessionFormInner({
  strategies,
  instruments,
  sources,
  availableCash,
  defaults,
}: {
  strategies: Strategy[];
  instruments: Instrument[];
  sources: DataSource[];
  availableCash?: string;
  defaults: { default_starting_capital: string; default_fee_bps: string; default_slippage_bps: string; default_allocation_pct: string };
}) {
  const router = useRouter();
  const search = useSearchParams();
  const create = useCreateSession();
  const strategyMap = useMemo(() => new Map(strategies.map((s) => [s.id, s])), [strategies]);
  const initialStrategy = strategyMap.get(search.get("strategy") ?? "") ?? strategies[0];

  const resolver: Resolver<FormInput, unknown, FormValues> = async (values, context, options) => {
    const base = await baseResolver(values, context, options);
    const parsed = paramsSchema(strategyMap.get(values.strategy_id)).safeParse(values.params ?? {});
    if (parsed.success) return base;
    const paramErrors: Record<string, { type: string; message: string }> = {};
    for (const issue of parsed.error.issues) {
      const key = String(issue.path[0] ?? "");
      if (key && !paramErrors[key]) paramErrors[key] = { type: "validate", message: issue.message };
    }
    return { values: {}, errors: { ...base.errors, params: paramErrors } } as Awaited<ReturnType<typeof baseResolver>>;
  };

  const form = useForm<FormInput, unknown, FormValues>({
    resolver,
    mode: "onTouched",
    defaultValues: {
      name: "",
      asset_class: "crypto",
      instrument: "BTC-USD",
      source: "coinbase",
      interval: "1m",
      strategy_id: initialStrategy?.id ?? "",
      starting_capital: Number(defaults.default_starting_capital),
      allocation_pct: Number(defaults.default_allocation_pct),
      fee_bps: Number(defaults.default_fee_bps),
      slippage_bps: Number(defaults.default_slippage_bps),
      start_now: true,
      params: defaultParamValues(initialStrategy),
    },
  });
  const { control, register, setValue, formState } = form;
  const errors = formState.errors;
  const [assetClass, symbol, source, interval, strategyId] = useWatch({
    control,
    name: ["asset_class", "instrument", "source", "interval", "strategy_id"],
  });
  const strategy = strategyMap.get(strategyId);
  const instrument = instruments.find((i) => i.symbol === symbol);
  const sourceInfo = useMemo(() => new Map(sources.map((s) => [s.id, s])), [sources]);

  const liveSources = useMemo(
    () =>
      (instrument?.sources ?? [])
        .filter((s) => s.live && sourceInfo.get(s.source_id)?.supports_live)
        .map((s) => ({ ...s, info: sourceInfo.get(s.source_id) })),
    [instrument, sourceInfo],
  );
  const current = liveSources.find((s) => s.source_id === source);
  const intervals = (current?.intervals ?? []).filter((iv): iv is Interval => LIVE_INTERVALS.includes(iv as Interval));

  useEffect(() => {
    if (instrument && instrument.asset_class !== assetClass) {
      const first = instruments.find((i) => i.asset_class === assetClass);
      if (first) setValue("instrument", first.symbol);
    }
  }, [assetClass, instrument, instruments, setValue]);
  useEffect(() => {
    if (liveSources.length && (!current || !current.info?.configured)) {
      const fallback = liveSources.find((s) => s.info?.configured) ?? liveSources[0];
      setValue("source", fallback.source_id);
    }
  }, [liveSources, current, setValue]);
  useEffect(() => {
    if (intervals.length && !intervals.includes(interval as Interval)) setValue("interval", intervals[0]);
  }, [intervals, interval, setValue]);
  useEffect(() => {
    if (strategy) setValue("params", defaultParamValues(strategy));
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
        interval: values.interval as Interval,
        starting_capital: String(values.starting_capital),
        allocation_pct: String(values.allocation_pct),
        fee_bps: String(values.fee_bps),
        slippage_bps: String(values.slippage_bps),
      },
      {
        onSuccess: async (session) => {
          if (values.start_now) {
            try {
              await api(`/paper-sessions/${session.id}/start`, { method: "POST" });
            } catch (error) {
              toast.error(`Created, but could not start: ${errorMessage(error)}`);
            }
          }
          toast.success(values.start_now ? "Session started" : "Session created");
          router.push(`/paper/${session.id}`);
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
  const synthetic = current?.info?.is_synthetic ?? false;

  return (
    <Card>
      <CardHeader>
        <CardTitle>New paper-trading session</CardTitle>
        <CardDescription>
          Virtual capital is reserved from your main account{availableCash ? ` (available ${formatMoney(availableCash)})` : ""} and returned when you
          stop the session.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} noValidate aria-label="Create paper-trading session" className="grid gap-5 md:grid-cols-2 xl:grid-cols-4">
          <div className="space-y-2 md:col-span-2 xl:col-span-4">
            <Label id="paper-asset-class">Asset class</Label>
            <Controller
              control={control}
              name="asset_class"
              render={({ field }) => (
                <ToggleGroup type="single" variant="outline" value={field.value} onValueChange={(v) => v && field.onChange(v)} aria-labelledby="paper-asset-class">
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
            <Label htmlFor="paper-instrument">Instrument</Label>
            <Controller
              control={control}
              name="instrument"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger id="paper-instrument" className="w-full">
                    <SelectValue />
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
          </div>
          <div className="space-y-2">
            <Label htmlFor="paper-source">Live market data</Label>
            <Controller
              control={control}
              name="source"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger id="paper-source" className="w-full">
                    <SelectValue placeholder="Choose a provider" />
                  </SelectTrigger>
                  <SelectContent>
                    {liveSources.map((s) => (
                      <SelectItem key={s.source_id} value={s.source_id} disabled={!s.info?.configured}>
                        {s.info?.name ?? s.source_id}
                        {s.info?.configured ? "" : " — not configured"}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            />
            <FieldError message={errors.source?.message} />
          </div>
          <div className="space-y-2">
            <Label htmlFor="paper-interval">Candle interval</Label>
            <Controller
              control={control}
              name="interval"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger id="paper-interval" className="w-full">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {intervals.map((iv) => (
                      <SelectItem key={iv} value={iv}>
                        {INTERVAL_LABELS[iv]}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="paper-strategy">Strategy</Label>
            <Controller
              control={control}
              name="strategy_id"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger id="paper-strategy" className="w-full">
                    <SelectValue />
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
          </div>
          {current?.info ? (
            <Alert className={synthetic ? "border-warning/40 bg-warning/5 md:col-span-2 xl:col-span-4" : "md:col-span-2 xl:col-span-4"}>
              <AlertDescription className="flex flex-wrap items-center gap-2">
                {synthetic ? (
                  <Badge variant="outline" className="border-warning/50 text-warning">
                    SIMULATED FEED
                  </Badge>
                ) : (
                  <Badge variant="outline">LIVE DATA</Badge>
                )}
                {current.info.data_notice}
              </AlertDescription>
            </Alert>
          ) : null}
          {strategy?.parameters.map((p) => (
            <div key={`${strategy.id}-${p.name}`} className="space-y-2">
              <Label htmlFor={`paper-param-${p.name}`}>{p.label}</Label>
              <Input
                id={`paper-param-${p.name}`}
                type="number"
                step={p.step}
                min={p.minimum ?? undefined}
                max={p.maximum ?? undefined}
                aria-invalid={!!paramErrors[p.name]}
                {...register(`params.${p.name}` as const)}
              />
              <p className="text-xs text-muted-foreground">
                Range {p.minimum}–{p.maximum}
              </p>
              <FieldError message={paramErrors[p.name]?.message} />
            </div>
          ))}
          <div className="space-y-2">
            <Label htmlFor="paper-capital">Virtual capital (USD)</Label>
            <Input id="paper-capital" type="number" step="100" aria-invalid={!!errors.starting_capital} {...register("starting_capital")} />
            <FieldError message={errors.starting_capital?.message} />
          </div>
          <div className="space-y-2">
            <Label htmlFor="paper-allocation">Allocation per buy (%)</Label>
            <Input id="paper-allocation" type="number" step="1" aria-invalid={!!errors.allocation_pct} {...register("allocation_pct")} />
            <FieldError message={errors.allocation_pct?.message} />
          </div>
          <div className="space-y-2">
            <Label htmlFor="paper-fee">Fees (bps)</Label>
            <Input id="paper-fee" type="number" step="0.5" aria-invalid={!!errors.fee_bps} {...register("fee_bps")} />
            <FieldError message={errors.fee_bps?.message} />
          </div>
          <div className="space-y-2">
            <Label htmlFor="paper-slippage">Slippage (bps)</Label>
            <Input id="paper-slippage" type="number" step="0.5" aria-invalid={!!errors.slippage_bps} {...register("slippage_bps")} />
            <FieldError message={errors.slippage_bps?.message} />
          </div>
          <div className="space-y-2 md:col-span-2">
            <Label htmlFor="paper-name">Session name (optional)</Label>
            <Input id="paper-name" maxLength={120} placeholder="e.g. BTC 1m MA test" {...register("name")} />
          </div>
          <div className="flex items-end gap-3 md:col-span-2">
            <Controller
              control={control}
              name="start_now"
              render={({ field }) => (
                <div className="flex items-center gap-2 pb-2">
                  <Checkbox id="paper-start-now" checked={field.value} onCheckedChange={(c) => field.onChange(c === true)} />
                  <Label htmlFor="paper-start-now" className="text-sm font-normal">
                    Start immediately
                  </Label>
                </div>
              )}
            />
            <Button type="submit" className="ml-auto" disabled={create.isPending}>
              {create.isPending ? <Loader2 className="animate-spin" /> : <Radio />}
              Create session
            </Button>
          </div>
          {create.isError ? (
            <Alert variant="destructive" className="md:col-span-2 xl:col-span-4">
              <AlertDescription>{errorMessage(create.error)}</AlertDescription>
            </Alert>
          ) : null}
        </form>
      </CardContent>
    </Card>
  );
}
