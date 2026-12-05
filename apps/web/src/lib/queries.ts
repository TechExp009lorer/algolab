"use client";

/** TanStack Query hooks: the backend is the single source of truth for every screen. */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, type Query } from "@/lib/api";
import type {
  BacktestCreate,
  BacktestDetail,
  BacktestSummary,
  ChartData,
  CompareItem,
  CsvImport,
  Dashboard,
  DataSource,
  Dataset,
  EquitySeries,
  Fill,
  Instrument,
  LedgerEntry,
  Me,
  Order,
  Page,
  PaperSessionDetail,
  PaperSessionSummary,
  PortfolioPosition,
  PortfolioSummary,
  SessionCreate,
  SimEvent,
  Strategy,
  StrategyPreview,
  TimePoint,
  Trade,
  TradeHistoryItem,
  User,
  UserSettings,
} from "@/lib/types";

export const qk = {
  me: ["me"] as const,
  dashboard: ["dashboard"] as const,
  strategies: ["strategies"] as const,
  instruments: ["instruments"] as const,
  sources: ["sources"] as const,
  datasets: (filters: Query) => ["datasets", filters] as const,
  backtests: (params: Query) => ["backtests", params] as const,
  backtest: (id: string) => ["backtest", id] as const,
  backtestPart: (id: string, part: string, params?: Query) => ["backtest", id, part, params ?? {}] as const,
  compare: (ids: string[]) => ["compare", ...ids] as const,
  sessions: ["paper-sessions"] as const,
  session: (id: string) => ["paper-session", id] as const,
  sessionPart: (id: string, part: string, params?: Query) => ["paper-session", id, part, params ?? {}] as const,
  portfolio: ["portfolio"] as const,
  portfolioPart: (part: string, params?: Query) => ["portfolio", part, params ?? {}] as const,
  trades: (params: Query) => ["trades", params] as const,
};

const ACTIVE_RUN = new Set(["queued", "running"]);
const LIVE_SESSION = new Set(["initializing", "running"]);

// ------------------------------------------------------------------ account ------------------------

export function useMe() {
  return useQuery({ queryKey: qk.me, queryFn: () => api<Me>("/auth/me"), retry: false, staleTime: 60_000 });
}

export function useLogin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; password: string }) => api<Me>("/auth/login", { method: "POST", body }),
    onSuccess: (me) => {
      qc.clear();
      qc.setQueryData(qk.me, me);
    },
  });
}

export function useRegister() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; password: string; display_name: string }) =>
      api<Me>("/auth/register", { method: "POST", body }),
    onSuccess: (me) => {
      qc.clear();
      qc.setQueryData(qk.me, me);
    },
  });
}

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>("/auth/logout", { method: "POST" }),
    onSettled: () => qc.clear(),
  });
}

export function useUpdateSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<Record<keyof UserSettings, string>>) =>
      api<UserSettings>("/me/settings", { method: "PATCH", body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.me }),
  });
}

export function useUpdateProfile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { display_name: string }) => api<User>("/me/profile", { method: "PATCH", body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.me }),
  });
}

export function useChangePassword() {
  return useMutation({
    mutationFn: (body: { current_password: string; new_password: string }) =>
      api<void>("/me/password", { method: "POST", body }),
  });
}

export function useResetVirtualAccount() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { initial_balance: string }) =>
      api<{ cash_balance: string }>("/me/virtual-account/reset", { method: "POST", body }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: qk.portfolio });
      void qc.invalidateQueries({ queryKey: qk.dashboard });
    },
  });
}

// ------------------------------------------------------------------ reference data -----------------

export function useStrategies() {
  return useQuery({ queryKey: qk.strategies, queryFn: () => api<Strategy[]>("/strategies"), staleTime: 10 * 60_000 });
}

export function useInstruments() {
  return useQuery({ queryKey: qk.instruments, queryFn: () => api<Instrument[]>("/instruments"), staleTime: 10 * 60_000 });
}

export function useSources() {
  return useQuery({
    queryKey: qk.sources,
    queryFn: () => api<DataSource[]>("/market-data/sources"),
    staleTime: 60_000,
    refetchInterval: 60_000,
  });
}

export function useDatasets(filters: Query = {}) {
  return useQuery({
    queryKey: qk.datasets(filters),
    queryFn: () => api<Dataset[]>("/market-data/datasets", { query: filters }),
  });
}

export function useImportCsv() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (form: FormData) => api<CsvImport>("/market-data/datasets/import", { method: "POST", body: form }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["datasets"] }),
  });
}

export function useDeleteDataset() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/market-data/datasets/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["datasets"] }),
  });
}

export function useStrategyPreview() {
  return useMutation({
    mutationFn: ({ strategyId, body }: { strategyId: string; body: Record<string, unknown> }) =>
      api<StrategyPreview>(`/strategies/${strategyId}/preview`, { method: "POST", body }),
  });
}

// ------------------------------------------------------------------ dashboard ----------------------

export function useDashboard() {
  return useQuery({ queryKey: qk.dashboard, queryFn: () => api<Dashboard>("/dashboard"), refetchInterval: 30_000 });
}

// ------------------------------------------------------------------ backtests ----------------------

export function useBacktests(params: Query) {
  return useQuery({
    queryKey: qk.backtests(params),
    queryFn: () => api<Page<BacktestSummary>>("/backtests", { query: params }),
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.items.some((b) => ACTIVE_RUN.has(b.status)) ? 2_000 : false,
  });
}

export function useBacktest(id: string) {
  return useQuery({
    queryKey: qk.backtest(id),
    queryFn: () => api<BacktestDetail>(`/backtests/${id}`),
    refetchInterval: (query) => (query.state.data && ACTIVE_RUN.has(query.state.data.status) ? 1_000 : false),
  });
}

export function useBacktestChart(id: string, enabled: boolean) {
  return useQuery({
    queryKey: qk.backtestPart(id, "chart"),
    queryFn: () => api<ChartData>(`/backtests/${id}/chart`),
    enabled,
    staleTime: Infinity,
  });
}

export function useBacktestEquity(id: string, enabled: boolean) {
  return useQuery({
    queryKey: qk.backtestPart(id, "equity"),
    queryFn: () => api<EquitySeries>(`/backtests/${id}/equity`, { query: { max_points: 1500 } }),
    enabled,
    staleTime: Infinity,
  });
}

export function useBacktestTrades(id: string, params: Query, enabled: boolean) {
  return useQuery({
    queryKey: qk.backtestPart(id, "trades", params),
    queryFn: () => api<Page<Trade>>(`/backtests/${id}/trades`, { query: params }),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useBacktestFills(id: string, params: Query, enabled: boolean) {
  return useQuery({
    queryKey: qk.backtestPart(id, "fills", params),
    queryFn: () => api<Page<Fill>>(`/backtests/${id}/fills`, { query: params }),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useBacktestOrders(id: string, params: Query, enabled: boolean) {
  return useQuery({
    queryKey: qk.backtestPart(id, "orders", params),
    queryFn: () => api<Page<Order>>(`/backtests/${id}/orders`, { query: params }),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useBacktestEvents(id: string, params: Query, enabled: boolean) {
  return useQuery({
    queryKey: qk.backtestPart(id, "events", params),
    queryFn: () => api<Page<SimEvent>>(`/backtests/${id}/events`, { query: params }),
    enabled,
    placeholderData: keepPreviousData,
  });
}

export function useCreateBacktest() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: BacktestCreate) => api<{ id: string; status: string }>("/backtests", { method: "POST", body }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["backtests"] });
      void qc.invalidateQueries({ queryKey: qk.dashboard });
    },
  });
}

export function useCancelBacktest() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<BacktestDetail>(`/backtests/${id}/cancel`, { method: "POST" }),
    onSuccess: (data) => {
      qc.setQueryData(qk.backtest(data.id), data);
      void qc.invalidateQueries({ queryKey: ["backtests"] });
    },
  });
}

export function useDeleteBacktest() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/backtests/${id}`, { method: "DELETE" }),
    onSuccess: (_, id) => {
      qc.removeQueries({ queryKey: qk.backtest(id) });
      void qc.invalidateQueries({ queryKey: ["backtests"] });
      void qc.invalidateQueries({ queryKey: qk.dashboard });
    },
  });
}

export function useCompare(ids: string[]) {
  return useQuery({
    queryKey: qk.compare(ids),
    queryFn: () => api<CompareItem[]>("/backtests/compare", { query: { ids } }),
    enabled: ids.length >= 2,
  });
}

// ------------------------------------------------------------------ paper trading ------------------

export function usePaperSessions() {
  return useQuery({
    queryKey: qk.sessions,
    queryFn: () => api<PaperSessionSummary[]>("/paper-sessions"),
    refetchInterval: 15_000,
  });
}

export function usePaperSession(id: string) {
  return useQuery({
    queryKey: qk.session(id),
    queryFn: () => api<PaperSessionDetail>(`/paper-sessions/${id}`),
    refetchInterval: (query) => {
      const s = query.state.data;
      if (!s) return false;
      if (LIVE_SESSION.has(s.status)) return 10_000;
      if (s.status === "stopped" && !s.capital_released_at) return 10_000;
      return false;
    },
  });
}

export function useSessionPart<T>(id: string, part: "orders" | "fills" | "trades" | "events" | "equity" | "chart", params?: Query) {
  return useQuery({
    queryKey: qk.sessionPart(id, part, params),
    queryFn: () => api<T>(`/paper-sessions/${id}/${part}`, { query: params }),
    placeholderData: keepPreviousData,
  });
}

export function useCreateSession() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: SessionCreate) => api<PaperSessionDetail>("/paper-sessions", { method: "POST", body }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: qk.sessions });
      void qc.invalidateQueries({ queryKey: qk.portfolio });
      void qc.invalidateQueries({ queryKey: qk.dashboard });
    },
  });
}

export function useSessionAction(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (action: "start" | "pause" | "resume" | "stop") =>
      api<PaperSessionDetail>(`/paper-sessions/${id}/${action}`, { method: "POST" }),
    onSuccess: (data) => {
      qc.setQueryData(qk.session(id), data);
      void qc.invalidateQueries({ queryKey: ["paper-session", id] });
      void qc.invalidateQueries({ queryKey: qk.sessions });
      void qc.invalidateQueries({ queryKey: qk.portfolio });
      void qc.invalidateQueries({ queryKey: qk.dashboard });
    },
  });
}

// ------------------------------------------------------------------ portfolio & trades -------------

export function usePortfolioSummary() {
  return useQuery({
    queryKey: qk.portfolioPart("summary"),
    queryFn: () => api<PortfolioSummary>("/portfolio/summary"),
    refetchInterval: 20_000,
  });
}

export function usePositions() {
  return useQuery({
    queryKey: qk.portfolioPart("positions"),
    queryFn: () => api<PortfolioPosition[]>("/portfolio/positions"),
    refetchInterval: 20_000,
  });
}

export function usePortfolioEquity() {
  return useQuery({
    queryKey: qk.portfolioPart("equity"),
    queryFn: () => api<TimePoint[]>("/portfolio/equity"),
    refetchInterval: 60_000,
  });
}

export function useLedger(params: Query) {
  return useQuery({
    queryKey: qk.portfolioPart("ledger", params),
    queryFn: () => api<Page<LedgerEntry>>("/portfolio/ledger", { query: params }),
    placeholderData: keepPreviousData,
  });
}

export function useTradeHistory(params: Query) {
  return useQuery({
    queryKey: qk.trades(params),
    queryFn: () => api<Page<TradeHistoryItem>>("/trades", { query: params }),
    placeholderData: keepPreviousData,
  });
}
