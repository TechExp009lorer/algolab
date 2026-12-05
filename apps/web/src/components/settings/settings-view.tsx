"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2, Save } from "lucide-react";
import { useTheme } from "next-themes";
import { useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { ErrorState, LoadingState } from "@/components/common/states";
import { Money } from "@/components/common/values";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { errorMessage } from "@/lib/api";
import {
  useChangePassword,
  useMe,
  usePortfolioSummary,
  useResetVirtualAccount,
  useUpdateProfile,
  useUpdateSettings,
} from "@/lib/queries";
import type { Me } from "@/lib/types";

function FieldError({ message }: { message?: string }) {
  return message ? (
    <p role="alert" className="text-xs text-destructive">
      {message}
    </p>
  ) : null;
}

export function SettingsView() {
  const me = useMe();
  if (me.isPending) return <LoadingState />;
  if (me.isError) return <ErrorState error={me.error} onRetry={() => void me.refetch()} />;
  return (
    <div className="grid gap-6 xl:grid-cols-2">
      <ProfileCard me={me.data} />
      <AppearanceCard me={me.data} />
      <DefaultsCard me={me.data} />
      <VirtualAccountCard />
      <PasswordCard />
    </div>
  );
}

function ProfileCard({ me }: { me: Me }) {
  const update = useUpdateProfile();
  const form = useForm<{ display_name: string }>({
    resolver: zodResolver(z.object({ display_name: z.string().trim().min(1, "Required").max(80) })),
    defaultValues: { display_name: me.user.display_name },
  });
  return (
    <Card>
      <CardHeader>
        <CardTitle>Profile</CardTitle>
        <CardDescription>Signed in as {me.user.email}</CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="space-y-3"
          aria-label="Profile"
          onSubmit={form.handleSubmit((v) =>
            update.mutate(v, { onSuccess: () => toast.success("Profile updated"), onError: (e) => toast.error(errorMessage(e)) }),
          )}
        >
          <div className="space-y-1.5">
            <Label htmlFor="settings-name">Display name</Label>
            <Input id="settings-name" {...form.register("display_name")} aria-invalid={!!form.formState.errors.display_name} />
            <FieldError message={form.formState.errors.display_name?.message} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="settings-email">Email</Label>
            <Input id="settings-email" value={me.user.email} readOnly disabled />
          </div>
          <Button type="submit" disabled={update.isPending}>
            {update.isPending ? <Loader2 className="animate-spin" /> : <Save />} Save profile
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function AppearanceCard({ me }: { me: Me }) {
  const update = useUpdateSettings();
  const { setTheme } = useTheme();
  const zones = useMemo(() => {
    try {
      return ["UTC", ...Intl.supportedValuesOf("timeZone").filter((z) => z !== "UTC")];
    } catch {
      return ["UTC", "America/New_York", "Europe/London", "Asia/Kolkata", "Asia/Tokyo"];
    }
  }, []);
  const save = (patch: Record<string, string>, message: string) =>
    update.mutate(patch, { onSuccess: () => toast.success(message), onError: (e) => toast.error(errorMessage(e)) });
  return (
    <Card>
      <CardHeader>
        <CardTitle>Appearance &amp; time</CardTitle>
        <CardDescription>Stored on your account and applied on every device.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="settings-theme">Theme</Label>
          <Select
            defaultValue={me.settings.theme}
            onValueChange={(theme) => {
              setTheme(theme);
              save({ theme }, "Theme saved");
            }}
          >
            <SelectTrigger id="settings-theme" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="dark">Dark (default)</SelectItem>
              <SelectItem value="light">Light</SelectItem>
              <SelectItem value="system">Match system</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="settings-tz">Display time zone</Label>
          <Select defaultValue={me.settings.display_timezone} onValueChange={(tz) => save({ display_timezone: tz }, "Time zone saved")}>
            <SelectTrigger id="settings-tz" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="max-h-72">
              {zones.map((z) => (
                <SelectItem key={z} value={z}>
                  {z}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <p className="text-xs text-muted-foreground">All data is stored in UTC; this only changes how timestamps are displayed.</p>
        </div>
      </CardContent>
    </Card>
  );
}

const defaultsSchema = z.object({
  default_starting_capital: z.coerce.number({ error: "Enter an amount" }).min(100, "Minimum $100").max(100_000_000),
  default_allocation_pct: z.coerce.number({ error: "Enter a percentage" }).gt(0).max(100, "At most 100%"),
  default_fee_bps: z.coerce.number({ error: "Enter basis points" }).min(0).max(500, "At most 500 bps"),
  default_slippage_bps: z.coerce.number({ error: "Enter basis points" }).min(0).max(500, "At most 500 bps"),
});

function DefaultsCard({ me }: { me: Me }) {
  const update = useUpdateSettings();
  const form = useForm<z.input<typeof defaultsSchema>, unknown, z.output<typeof defaultsSchema>>({
    resolver: zodResolver(defaultsSchema),
    defaultValues: {
      default_starting_capital: Number(me.settings.default_starting_capital),
      default_allocation_pct: Number(me.settings.default_allocation_pct),
      default_fee_bps: Number(me.settings.default_fee_bps),
      default_slippage_bps: Number(me.settings.default_slippage_bps),
    },
  });
  const errors = form.formState.errors;
  const fields = [
    { name: "default_starting_capital", label: "Starting capital (USD)", help: "Pre-filled in new backtests and sessions." },
    { name: "default_allocation_pct", label: "Allocation per buy (%)", help: "Share of available cash spent on each buy signal." },
    { name: "default_fee_bps", label: "Trading fee (bps)", help: "Charged on every fill's notional value (10 bps = 0.10%)." },
    { name: "default_slippage_bps", label: "Slippage (bps)", help: "Adverse price adjustment applied to every fill." },
  ] as const;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Simulation defaults</CardTitle>
        <CardDescription>Defaults for new simulations; every run stores the exact values it used.</CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="grid gap-4 sm:grid-cols-2"
          aria-label="Simulation defaults"
          onSubmit={form.handleSubmit((v) =>
            update.mutate(
              Object.fromEntries(Object.entries(v).map(([k, val]) => [k, String(val)])),
              { onSuccess: () => toast.success("Defaults saved"), onError: (e) => toast.error(errorMessage(e)) },
            ),
          )}
        >
          {fields.map((f) => (
            <div key={f.name} className="space-y-1.5">
              <Label htmlFor={f.name}>{f.label}</Label>
              <Input id={f.name} type="number" step="any" aria-invalid={!!errors[f.name]} {...form.register(f.name)} />
              <p className="text-xs text-muted-foreground">{f.help}</p>
              <FieldError message={errors[f.name]?.message} />
            </div>
          ))}
          <Button type="submit" disabled={update.isPending} className="sm:col-span-2">
            {update.isPending ? <Loader2 className="animate-spin" /> : <Save />} Save defaults
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

function VirtualAccountCard() {
  const summary = usePortfolioSummary();
  const reset = useResetVirtualAccount();
  const [amount, setAmount] = useState("100000");
  const valid = Number(amount) >= 1000 && Number(amount) <= 100_000_000;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Virtual account</CardTitle>
        <CardDescription>The main virtual balance that funds paper-trading sessions. No real money is ever involved.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        {summary.data ? (
          <dl className="grid grid-cols-2 gap-3">
            <div>
              <dt className="text-xs text-muted-foreground">Starting balance</dt>
              <dd className="font-medium">
                <Money value={summary.data.starting_balance} />
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Total value</dt>
              <dd className="font-medium">
                <Money value={summary.data.total_value} />
              </dd>
            </div>
          </dl>
        ) : null}
        <div className="space-y-1.5">
          <Label htmlFor="reset-amount">Reset to balance (USD)</Label>
          <Input id="reset-amount" type="number" min={1000} step={1000} value={amount} onChange={(e) => setAmount(e.target.value)} aria-invalid={!valid} />
          <p className="text-xs text-muted-foreground">
            Allowed only when no paper-trading session holds capital. Past simulations are kept; portfolio P&amp;L restarts from the new balance.
          </p>
        </div>
        <AlertDialog>
          <AlertDialogTrigger asChild>
            <Button variant="outline" disabled={!valid || reset.isPending}>
              Reset virtual account
            </Button>
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>Reset the virtual account?</AlertDialogTitle>
              <AlertDialogDescription>
                Your main virtual cash becomes {Number(amount).toLocaleString("en-US", { style: "currency", currency: "USD" })} and portfolio
                statistics restart. This is recorded in the ledger as a reset adjustment.
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Cancel</AlertDialogCancel>
              <AlertDialogAction
                onClick={() =>
                  reset.mutate(
                    { initial_balance: amount },
                    { onSuccess: () => toast.success("Virtual account reset"), onError: (e) => toast.error(errorMessage(e)) },
                  )
                }
              >
                Reset
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </CardContent>
    </Card>
  );
}

const passwordSchema = z
  .object({
    current_password: z.string().min(1, "Required"),
    new_password: z
      .string()
      .min(10, "Use at least 10 characters")
      .max(128)
      .regex(/[A-Za-z]/, "Include a letter")
      .regex(/\d/, "Include a number"),
    confirm: z.string(),
  })
  .refine((v) => v.new_password === v.confirm, { path: ["confirm"], message: "Passwords do not match" });

function PasswordCard() {
  const change = useChangePassword();
  const form = useForm<z.infer<typeof passwordSchema>>({
    resolver: zodResolver(passwordSchema),
    defaultValues: { current_password: "", new_password: "", confirm: "" },
  });
  const errors = form.formState.errors;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Security</CardTitle>
        <CardDescription>Changing your password signs out your other sessions.</CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="space-y-3"
          aria-label="Change password"
          onSubmit={form.handleSubmit(({ current_password, new_password }) =>
            change.mutate(
              { current_password, new_password },
              {
                onSuccess: () => {
                  toast.success("Password changed");
                  form.reset();
                },
                onError: (e) => toast.error(errorMessage(e)),
              },
            ),
          )}
        >
          <div className="space-y-1.5">
            <Label htmlFor="current_password">Current password</Label>
            <Input id="current_password" type="password" autoComplete="current-password" {...form.register("current_password")} />
            <FieldError message={errors.current_password?.message} />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="new_password">New password</Label>
              <Input id="new_password" type="password" autoComplete="new-password" {...form.register("new_password")} />
              <FieldError message={errors.new_password?.message} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="confirm_new">Confirm</Label>
              <Input id="confirm_new" type="password" autoComplete="new-password" {...form.register("confirm")} />
              <FieldError message={errors.confirm?.message} />
            </div>
          </div>
          <Button type="submit" disabled={change.isPending}>
            {change.isPending ? <Loader2 className="animate-spin" /> : null} Change password
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
