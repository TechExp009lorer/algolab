/** Friendly aliases for the API types generated from the backend's OpenAPI schema. */
import type { components } from "@algolab/shared";

type S = components["schemas"];

export type Page<T> = { items: T[]; page: number; page_size: number; total: number; pages: number };

export type Me = S["MeOut"];
export type User = S["UserOut"];
export type UserSettings = S["UserSettingsOut"];

export type Instrument = S["InstrumentOut"];
export type DataSource = S["SourceOut"];
export type Dataset = S["DatasetOut"];
export type Candle = S["CandleOut"];
export type Quote = S["QuoteOut"];
export type CsvImport = S["CsvImportOut"];

export type Strategy = S["StrategyOut"];
export type StrategyParameter = S["ParameterOut"];
export type StrategyConstraint = S["ConstraintOut"];
export type SeriesSpec = S["SeriesSpecOut"];
export type StrategyPreview = S["StrategyPreviewOut"];
export type SignalPoint = S["SignalOut"];
export type TimeValue = S["TimeValue"];

export type BacktestSummary = S["BacktestSummaryOut"];
export type BacktestDetail = S["BacktestDetailOut"];
export type Metrics = S["MetricsOut"];
export type CompareItem = S["CompareItemOut"];
export type BacktestCreate = S["BacktestCreate"];

export type Order = S["OrderOut"];
export type Fill = S["FillOut"];
export type Trade = S["TradeOut"];
export type SimEvent = S["EventOut"];
export type Position = S["PositionOut"];
export type EquitySeries = S["EquityOut"];
export type EquityPoint = S["EquityPointOut"];
export type ChartData = S["ChartOut"];
export type Marker = S["MarkerOut"];

export type PaperSessionSummary = S["PaperSessionSummaryOut"];
export type PaperSessionDetail = S["PaperSessionDetailOut"];
export type SessionCreate = S["SessionCreate"];

export type PortfolioSummary = S["PortfolioSummaryOut"];
export type PortfolioPosition = S["PortfolioPositionOut"];
export type LedgerEntry = S["LedgerEntryOut"];
export type TradeHistoryItem = S["TradeHistoryOut"];
export type Dashboard = S["DashboardOut"];
export type TimePoint = S["TimePointOut"];

export type Interval = "1m" | "5m" | "15m" | "1h" | "6h" | "1d";

export const INTERVAL_LABELS: Record<Interval, string> = {
  "1m": "1 minute",
  "5m": "5 minutes",
  "15m": "15 minutes",
  "1h": "1 hour",
  "6h": "6 hours",
  "1d": "1 day",
};
