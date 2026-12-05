/**
 * AUTO-GENERATED from the AlgoLab FastAPI OpenAPI schema by scripts/generate-api-types.mjs.
 * Do not edit by hand — run `npm run generate:api-types`.
 */

export interface paths {
    "/api/v1/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign in (sets HttpOnly session cookie) */
        post: operations["login_api_v1_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sign out (revokes the session) */
        post: operations["logout_api_v1_auth_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Current user */
        get: operations["me_api_v1_auth_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/refresh": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Rotate the session token and extend its lifetime */
        post: operations["refresh_api_v1_auth_refresh_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/register": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create an account */
        post: operations["register_api_v1_auth_register_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Saved backtests (paginated, filterable) */
        get: operations["list_backtests_api_v1_backtests_get"];
        put?: never;
        /** Submit a backtest */
        post: operations["create_backtest_api_v1_backtests_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Backtest settings, status, metrics and position */
        get: operations["get_backtest_api_v1_backtests__run_id__get"];
        put?: never;
        post?: never;
        /** Delete a saved backtest */
        delete: operations["delete_api_v1_backtests__run_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests/{run_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Cancel a queued or running backtest */
        post: operations["cancel_api_v1_backtests__run_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests/{run_id}/chart": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Candles, indicator overlays and fill markers */
        get: operations["get_chart_api_v1_backtests__run_id__chart_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests/{run_id}/equity": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Equity, benchmark and drawdown series */
        get: operations["get_equity_api_v1_backtests__run_id__equity_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests/{run_id}/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Simulation event log */
        get: operations["get_events_api_v1_backtests__run_id__events_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests/{run_id}/export/{kind}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Download results: trades.csv, round-trips.csv, equity.csv, metrics.csv or summary.json */
        get: operations["export_api_v1_backtests__run_id__export__kind__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests/{run_id}/fills": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Executed fills */
        get: operations["get_fills_api_v1_backtests__run_id__fills_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests/{run_id}/metrics": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Performance metrics */
        get: operations["get_metrics_api_v1_backtests__run_id__metrics_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests/{run_id}/orders": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Simulated orders (incl. rejected/expired) */
        get: operations["get_orders_api_v1_backtests__run_id__orders_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests/{run_id}/trades": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Completed round-trip trades */
        get: operations["get_trades_api_v1_backtests__run_id__trades_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/backtests/compare": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Compare 2-6 completed backtests */
        get: operations["compare_api_v1_backtests_compare_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/dashboard": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Dashboard: portfolio, equity curve, recent activity */
        get: operations["dashboard_api_v1_dashboard_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/health/live": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Liveness probe (process is up) */
        get: operations["live_api_v1_health_live_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/health/ready": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Readiness probe (database, migrations and Redis reachable) */
        get: operations["ready_api_v1_health_ready_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/health/workers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Celery worker heartbeat (which queues are being consumed) */
        get: operations["workers_api_v1_health_workers_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/instruments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Tradable (virtual) instruments */
        get: operations["list_instruments_api_v1_instruments_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/market-data/candles": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Historical candles (cached; max 5000) */
        get: operations["get_candles_api_v1_market_data_candles_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/market-data/datasets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Datasets available to the current user (demo, caches, own CSV imports) */
        get: operations["list_datasets_api_v1_market_data_datasets_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/market-data/datasets/{dataset_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete one of your CSV datasets */
        delete: operations["delete_dataset_api_v1_market_data_datasets__dataset_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/market-data/datasets/import": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Import historical OHLCV candles from a CSV file (private to you) */
        post: operations["import_csv_api_v1_market_data_datasets_import_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/market-data/quote": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Latest quote from a live provider */
        get: operations["get_quote_api_v1_market_data_quote_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/market-data/sources": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Market-data providers and their status */
        get: operations["list_sources_api_v1_market_data_sources_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Change password (signs out other sessions) */
        post: operations["change_password_api_v1_me_password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me/profile": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update profile */
        patch: operations["update_profile_api_v1_me_profile_patch"];
        trace?: never;
    };
    "/api/v1/me/settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** User settings and simulation defaults */
        get: operations["get_settings__api_v1_me_settings_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update settings / defaults */
        patch: operations["update_settings_api_v1_me_settings_patch"];
        trace?: never;
    };
    "/api/v1/me/virtual-account/reset": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reset the main virtual account balance
         * @description Allowed only when no paper-trading session holds reserved capital (all stopped and released).
         */
        post: operations["reset_virtual_account_api_v1_me_virtual_account_reset_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Your paper-trading sessions */
        get: operations["list_sessions_api_v1_paper_sessions_get"];
        put?: never;
        /** Create a live paper-trading session (reserves virtual capital) */
        post: operations["create_session_api_v1_paper_sessions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Session state, account and position */
        get: operations["get_session_api_v1_paper_sessions__session_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}/chart": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Live candles, indicators and fill markers */
        get: operations["chart_api_v1_paper_sessions__session_id__chart_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}/equity": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Session equity over time */
        get: operations["equity_api_v1_paper_sessions__session_id__equity_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Session event log (newest first) */
        get: operations["events_api_v1_paper_sessions__session_id__events_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}/fills": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Session fills */
        get: operations["fills_api_v1_paper_sessions__session_id__fills_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}/orders": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Session orders */
        get: operations["orders_api_v1_paper_sessions__session_id__orders_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}/pause": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Pause execution */
        post: operations["pause_api_v1_paper_sessions__session_id__pause_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}/resume": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Resume execution */
        post: operations["resume_api_v1_paper_sessions__session_id__resume_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}/start": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Start (warm-up, then run) */
        post: operations["start_api_v1_paper_sessions__session_id__start_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}/stop": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Stop permanently (liquidates any position, then returns capital) */
        post: operations["stop_api_v1_paper_sessions__session_id__stop_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}/stream": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Server-Sent Events: live session updates (reconnect with EventSource) */
        get: operations["stream_api_v1_paper_sessions__session_id__stream_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/paper-sessions/{session_id}/trades": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Completed round trips */
        get: operations["trades_api_v1_paper_sessions__session_id__trades_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/portfolio/equity": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Total portfolio value over time */
        get: operations["equity_api_v1_portfolio_equity_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/portfolio/ledger": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Virtual cash ledger (main + sessions) */
        get: operations["ledger_api_v1_portfolio_ledger_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/portfolio/positions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Open positions in live sessions */
        get: operations["positions_api_v1_portfolio_positions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/portfolio/summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Virtual portfolio totals and P&L */
        get: operations["summary_api_v1_portfolio_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/strategies": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Strategy definitions, rules and parameter schemas */
        get: operations["list_strategies_api_v1_strategies_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/strategies/{strategy_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One strategy definition */
        get: operations["get_strategy_api_v1_strategies__strategy_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/strategies/{strategy_id}/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Indicator and signal outputs over historical data (no orders are simulated) */
        post: operations["preview_api_v1_strategies__strategy_id__preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/trades": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Executed trades across all simulations */
        get: operations["trades_api_v1_trades_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/trades/export.csv": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Download the (filtered) trade history as CSV */
        get: operations["export_trades_api_v1_trades_export_csv_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AllocationOut */
        AllocationOut: {
            /** Kind */
            kind: string;
            /** Label */
            label: string;
            /** Pct */
            pct: string | null;
            /** Value */
            value: string;
        };
        /** BacktestCreate */
        BacktestCreate: {
            /**
             * Allocation Pct
             * @default 100
             */
            allocation_pct: number | string;
            /** Dataset Id */
            dataset_id?: string | null;
            /**
             * End Date
             * Format: date
             */
            end_date: string;
            /**
             * Fee Bps
             * @default 10
             */
            fee_bps: number | string;
            /** Instrument */
            instrument: string;
            interval: components["schemas"]["Interval"];
            /** Name */
            name?: string | null;
            /** Params */
            params?: {
                [key: string]: number;
            };
            /**
             * Slippage Bps
             * @default 5
             */
            slippage_bps: number | string;
            /** Source */
            source: string;
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
            /**
             * Starting Capital
             * @default 10000
             */
            starting_capital: number | string;
            /** Strategy Id */
            strategy_id: string;
        };
        /** BacktestCreatedOut */
        BacktestCreatedOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Status */
            status: string;
        };
        /** BacktestDetailOut */
        BacktestDetailOut: {
            /** Allocation Pct */
            allocation_pct: string;
            /** Asset Class */
            asset_class: string;
            /** Benchmark Return Pct */
            benchmark_return_pct?: string | null;
            /** Candles Used */
            candles_used: number | null;
            /** Closed Trades */
            closed_trades?: number | null;
            /** Completed At */
            completed_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Data Fingerprint */
            data_fingerprint: string | null;
            /** Data Quality */
            data_quality: {
                [key: string]: unknown;
            } | null;
            dataset: components["schemas"]["DatasetOut"] | null;
            /**
             * End At
             * Format: date-time
             */
            end_at: string;
            /** Engine Version */
            engine_version: string;
            /** Error Message */
            error_message: string | null;
            /** Fee Bps */
            fee_bps: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Instrument */
            instrument: string;
            /** Interval */
            interval: string;
            /** Is Demo Data */
            is_demo_data: boolean;
            /** Max Drawdown Pct */
            max_drawdown_pct?: string | null;
            metrics: components["schemas"]["MetricsOut"] | null;
            /** Name */
            name: string;
            /** Net Pnl */
            net_pnl?: string | null;
            /** Params */
            params: {
                [key: string]: number;
            };
            position: components["schemas"]["PositionOut"] | null;
            /** Progress Message */
            progress_message: string | null;
            /** Return Pct */
            return_pct?: string | null;
            /** Risk Free Rate */
            risk_free_rate: string;
            /** Slippage Bps */
            slippage_bps: string;
            /** Source Id */
            source_id: string;
            /**
             * Start At
             * Format: date-time
             */
            start_at: string;
            /** Started At */
            started_at: string | null;
            /** Starting Capital */
            starting_capital: string;
            /** Status */
            status: string;
            /** Strategy Id */
            strategy_id: string;
            /** Strategy Name */
            strategy_name: string;
            /** Strategy Version */
            strategy_version: string;
            /** Warmup Candles */
            warmup_candles: number | null;
            /** Win Rate Pct */
            win_rate_pct?: string | null;
            /** Window Candles */
            window_candles: number | null;
        };
        /** BacktestStatsOut */
        BacktestStatsOut: {
            /** Average Return Pct */
            average_return_pct: string | null;
            /** Best Return Pct */
            best_return_pct: string | null;
            /** Completed */
            completed: number;
            /** Failed */
            failed: number;
            /** Running */
            running: number;
            /** Total */
            total: number;
        };
        /** BacktestSummaryOut */
        BacktestSummaryOut: {
            /** Asset Class */
            asset_class: string;
            /** Benchmark Return Pct */
            benchmark_return_pct?: string | null;
            /** Closed Trades */
            closed_trades?: number | null;
            /** Completed At */
            completed_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * End At
             * Format: date-time
             */
            end_at: string;
            /** Error Message */
            error_message: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Instrument */
            instrument: string;
            /** Interval */
            interval: string;
            /** Is Demo Data */
            is_demo_data: boolean;
            /** Max Drawdown Pct */
            max_drawdown_pct?: string | null;
            /** Name */
            name: string;
            /** Net Pnl */
            net_pnl?: string | null;
            /** Progress Message */
            progress_message: string | null;
            /** Return Pct */
            return_pct?: string | null;
            /** Source Id */
            source_id: string;
            /**
             * Start At
             * Format: date-time
             */
            start_at: string;
            /** Starting Capital */
            starting_capital: string;
            /** Status */
            status: string;
            /** Strategy Id */
            strategy_id: string;
            /** Strategy Name */
            strategy_name: string;
            /** Win Rate Pct */
            win_rate_pct?: string | null;
        };
        /** Body_import_csv_api_v1_market_data_datasets_import_post */
        Body_import_csv_api_v1_market_data_datasets_import_post: {
            /** File */
            file: string;
            /** Instrument */
            instrument: string;
            interval: components["schemas"]["Interval"];
            /**
             * Label
             * @default
             */
            label: string;
        };
        /** CandleOut */
        CandleOut: {
            /** Close */
            close: number;
            /** High */
            high: number;
            /** Low */
            low: number;
            /** Open */
            open: number;
            /** Time */
            time: number;
            /** Volume */
            volume: number;
        };
        /** CandlesOut */
        CandlesOut: {
            /** Candles */
            candles: components["schemas"]["CandleOut"][];
            /**
             * Dataset Id
             * Format: uuid
             */
            dataset_id: string;
            /** Instrument */
            instrument: string;
            /** Interval */
            interval: string;
            /** Is Synthetic */
            is_synthetic: boolean;
            /** Quality */
            quality?: {
                [key: string]: unknown;
            } | null;
            /** Source */
            source: string;
        };
        /** ChartOut */
        ChartOut: {
            /** Candles */
            candles: components["schemas"]["CandleOut"][];
            /**
             * Data Changed
             * @default false
             */
            data_changed: boolean;
            dataset?: components["schemas"]["DatasetOut"] | null;
            /** Indicator Specs */
            indicator_specs: components["schemas"]["SeriesSpecOut"][];
            /** Indicators */
            indicators: {
                [key: string]: components["schemas"]["TimeValue"][];
            };
            /** Markers */
            markers: components["schemas"]["MarkerOut"][];
            /** Params */
            params: {
                [key: string]: number;
            };
            /** Signals */
            signals: components["schemas"]["SignalOut"][];
        };
        /** CompareItemOut */
        CompareItemOut: {
            backtest: components["schemas"]["BacktestDetailOut"];
            /** Curve */
            curve: components["schemas"]["ComparePointOut"][];
        };
        /** ComparePointOut */
        ComparePointOut: {
            /** Benchmark Return Pct */
            benchmark_return_pct: number | null;
            /** Strategy Return Pct */
            strategy_return_pct: number;
            /** Time */
            time: number;
        };
        /** ConstraintOut */
        ConstraintOut: {
            /** Left */
            left: string;
            /** Message */
            message: string;
            /** Operator */
            operator: string;
            /** Right */
            right: string;
        };
        /** CsvImportOut */
        CsvImportOut: {
            dataset: components["schemas"]["DatasetOut"];
            /** Report */
            report: {
                [key: string]: unknown;
            };
        };
        /** DashboardOut */
        DashboardOut: {
            backtests: components["schemas"]["BacktestStatsOut"];
            /** Equity Curve */
            equity_curve: components["schemas"]["TimePointOut"][];
            portfolio: components["schemas"]["PortfolioSummaryOut"];
            /** Recent Backtests */
            recent_backtests: components["schemas"]["BacktestSummaryOut"][];
            /** Recent Sessions */
            recent_sessions: components["schemas"]["PaperSessionSummaryOut"][];
        };
        /** DatasetOut */
        DatasetOut: {
            /** Candle Count */
            candle_count: number;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** First Ts */
            first_ts: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Instrument */
            instrument: string;
            /** Interval */
            interval: string;
            /** Is Demo */
            is_demo: boolean;
            /** Kind */
            kind: string;
            /** Label */
            label: string;
            /** Last Ts */
            last_ts: string | null;
            /** Owned */
            owned: boolean;
            /** Quality Report */
            quality_report?: {
                [key: string]: unknown;
            } | null;
            /** Source Id */
            source_id: string;
            /** Version */
            version: string;
        };
        /** EquityOut */
        EquityOut: {
            /** Points */
            points: components["schemas"]["EquityPointOut"][];
            /** Starting Capital */
            starting_capital: string;
            /** Total Points */
            total_points: number;
        };
        /** EquityPointOut */
        EquityPointOut: {
            /** Benchmark */
            benchmark: number | null;
            /** Cash */
            cash: number;
            /** Drawdown Pct */
            drawdown_pct: number | null;
            /** Equity */
            equity: number;
            /** Position Value */
            position_value: number;
            /** Time */
            time: number;
        };
        /** ErrorInfo */
        ErrorInfo: {
            /** Code */
            code: string;
            /** Details */
            details?: unknown;
            /** Message */
            message: string;
        };
        /** ErrorResponse */
        ErrorResponse: {
            error: components["schemas"]["ErrorInfo"];
            /** Request Id */
            request_id?: string | null;
        };
        /** EventOut */
        EventOut: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Id */
            id: number;
            /** Message */
            message: string;
            /** Payload */
            payload: {
                [key: string]: unknown;
            };
            /** Severity */
            severity: string;
            /** Ts */
            ts: string | null;
            /** Type */
            type: string;
        };
        /** FillOut */
        FillOut: {
            /** Cash After */
            cash_after: string;
            /** Fee */
            fee: string;
            /**
             * Filled At
             * Format: date-time
             */
            filled_at: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Notional */
            notional: string;
            /**
             * Order Id
             * Format: uuid
             */
            order_id: string;
            /** Position After */
            position_after: string;
            /** Price */
            price: string;
            /** Price Source */
            price_source: string;
            /** Quantity */
            quantity: string;
            /** Realized Pnl */
            realized_pnl: string | null;
            /** Reference Price */
            reference_price: string;
            /** Seq */
            seq: number;
            /** Side */
            side: string;
            /** Slippage Cost */
            slippage_cost: string;
            /**
             * Source Ts
             * Format: date-time
             */
            source_ts: string;
        };
        /** InstrumentOut */
        InstrumentOut: {
            /** Asset Class */
            asset_class: string;
            /** Base Currency */
            base_currency: string;
            /** Default Source Id */
            default_source_id: string;
            /** Exchange */
            exchange: string;
            /** Id */
            id: number;
            /** Min Notional */
            min_notional: string;
            /** Min Quantity */
            min_quantity: string;
            /** Name */
            name: string;
            /** Price Increment */
            price_increment: string;
            /** Quantity Increment */
            quantity_increment: string;
            /** Quote Currency */
            quote_currency: string;
            /** Sources */
            sources?: components["schemas"]["InstrumentSourceOut"][];
            /** Symbol */
            symbol: string;
        };
        /** InstrumentSourceOut */
        InstrumentSourceOut: {
            /** Intervals */
            intervals: string[];
            /** Live */
            live: boolean;
            /** Source Id */
            source_id: string;
        };
        /**
         * Interval
         * @description Supported candle intervals. Values are the public API identifiers.
         * @enum {string}
         */
        Interval: "1m" | "5m" | "15m" | "1h" | "6h" | "1d";
        /** LedgerEntryOut */
        LedgerEntryOut: {
            /** Account Kind */
            account_kind: string;
            /** Account Label */
            account_label: string;
            /** Amount */
            amount: string;
            /** Balance After */
            balance_after: string;
            /** Description */
            description: string;
            /** Id */
            id: number;
            /** Session Id */
            session_id: string | null;
            /**
             * Ts
             * Format: date-time
             */
            ts: string;
            /** Type */
            type: string;
        };
        /** LoginRequest */
        LoginRequest: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
        };
        /**
         * MarkerOut
         * @description A chart marker for an actual simulated fill (not a mere signal).
         */
        MarkerOut: {
            /**
             * Fill Id
             * Format: uuid
             */
            fill_id: string;
            /**
             * Filled At
             * Format: date-time
             */
            filled_at: string;
            /** Price */
            price: string;
            /** Quantity */
            quantity: string;
            /** Side */
            side: string;
            /** Time */
            time: number;
        };
        /** MeOut */
        MeOut: {
            /** Csrf Token */
            csrf_token: string;
            /**
             * Session Expires At
             * Format: date-time
             */
            session_expires_at: string;
            settings: components["schemas"]["UserSettingsOut"];
            user: components["schemas"]["UserOut"];
        };
        /** MetricsOut */
        MetricsOut: {
            /** Avg Bars Held */
            avg_bars_held: string | null;
            /** Avg Loss */
            avg_loss: string | null;
            /** Avg Trade Return Pct */
            avg_trade_return_pct: string | null;
            /** Avg Win */
            avg_win: string | null;
            /** Benchmark Ending Equity */
            benchmark_ending_equity: string | null;
            /** Benchmark Entry Price */
            benchmark_entry_price: string | null;
            /** Benchmark Max Drawdown Pct */
            benchmark_max_drawdown_pct: string | null;
            /** Benchmark Net Pnl */
            benchmark_net_pnl: string | null;
            /** Benchmark Quantity */
            benchmark_quantity: string | null;
            /** Benchmark Return Pct */
            benchmark_return_pct: string | null;
            /** Benchmark Status */
            benchmark_status: string;
            /** Breakeven Trades */
            breakeven_trades: number;
            /** Closed Trades */
            closed_trades: number;
            /** Ending Equity */
            ending_equity: string;
            /** Excess Return Pct */
            excess_return_pct: string | null;
            /** Exposure Pct */
            exposure_pct: string | null;
            /** Fills Total */
            fills_total: number;
            /** Gross Loss */
            gross_loss: string;
            /** Gross Profit */
            gross_profit: string;
            /** Largest Loss */
            largest_loss: string | null;
            /** Largest Win */
            largest_win: string | null;
            /** Losing Trades */
            losing_trades: number;
            /** Max Drawdown Amount */
            max_drawdown_amount: string;
            /** Max Drawdown Pct */
            max_drawdown_pct: string;
            /** Max Drawdown Peak At */
            max_drawdown_peak_at: string | null;
            /** Max Drawdown Trough At */
            max_drawdown_trough_at: string | null;
            /** Net Pnl */
            net_pnl: string;
            /** Open Position */
            open_position: boolean;
            /** Orders Cancelled */
            orders_cancelled: number;
            /** Orders Expired */
            orders_expired: number;
            /** Orders Filled */
            orders_filled: number;
            /** Orders Rejected */
            orders_rejected: number;
            /** Orders Total */
            orders_total: number;
            /** Profit Factor */
            profit_factor: string | null;
            /** Profit Factor Status */
            profit_factor_status: string;
            /** Realized Pnl */
            realized_pnl: string;
            /** Return Pct */
            return_pct: string | null;
            /** Return Periods */
            return_periods: number;
            /** Risk Free Rate Annual */
            risk_free_rate_annual: string;
            /** Sharpe Periods Per Year */
            sharpe_periods_per_year: string;
            /** Sharpe Ratio */
            sharpe_ratio: string | null;
            /** Sharpe Status */
            sharpe_status: string;
            /** Starting Capital */
            starting_capital: string;
            /** Total Fees */
            total_fees: string;
            /** Total Slippage */
            total_slippage: string;
            /** Unrealized Pnl */
            unrealized_pnl: string;
            /** Warmup Candles */
            warmup_candles: number;
            /** Win Rate Pct */
            win_rate_pct: string | null;
            /** Window Candles */
            window_candles: number;
            /** Winning Trades */
            winning_trades: number;
        };
        /** OrderOut */
        OrderOut: {
            /**
             * Decision At
             * Format: date-time
             */
            decision_at: string;
            /** Decision Ts */
            decision_ts: string | null;
            /** Description */
            description: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Reason */
            reason: string;
            /** Requested Notional */
            requested_notional: string | null;
            /** Requested Quantity */
            requested_quantity: string | null;
            /** Resolved At */
            resolved_at: string | null;
            /** Seq */
            seq: number;
            /** Side */
            side: string;
            /** Status */
            status: string;
            /** Status Reason */
            status_reason: string | null;
        };
        /** PageOut[BacktestSummaryOut] */
        PageOut_BacktestSummaryOut_: {
            /** Items */
            items: components["schemas"]["BacktestSummaryOut"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Pages */
            pages: number;
            /** Total */
            total: number;
        };
        /** PageOut[EventOut] */
        PageOut_EventOut_: {
            /** Items */
            items: components["schemas"]["EventOut"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Pages */
            pages: number;
            /** Total */
            total: number;
        };
        /** PageOut[FillOut] */
        PageOut_FillOut_: {
            /** Items */
            items: components["schemas"]["FillOut"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Pages */
            pages: number;
            /** Total */
            total: number;
        };
        /** PageOut[LedgerEntryOut] */
        PageOut_LedgerEntryOut_: {
            /** Items */
            items: components["schemas"]["LedgerEntryOut"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Pages */
            pages: number;
            /** Total */
            total: number;
        };
        /** PageOut[OrderOut] */
        PageOut_OrderOut_: {
            /** Items */
            items: components["schemas"]["OrderOut"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Pages */
            pages: number;
            /** Total */
            total: number;
        };
        /** PageOut[TradeHistoryOut] */
        PageOut_TradeHistoryOut_: {
            /** Items */
            items: components["schemas"]["TradeHistoryOut"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Pages */
            pages: number;
            /** Total */
            total: number;
        };
        /** PageOut[TradeOut] */
        PageOut_TradeOut_: {
            /** Items */
            items: components["schemas"]["TradeOut"][];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Pages */
            pages: number;
            /** Total */
            total: number;
        };
        /** PaperSessionDetailOut */
        PaperSessionDetailOut: {
            account: components["schemas"]["SessionAccountOut"];
            /** Allocation Pct */
            allocation_pct: string;
            /** Asset Class */
            asset_class: string;
            /** Capital Released At */
            capital_released_at: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Data Status */
            data_status: string;
            /** Data Status Detail */
            data_status_detail: string | null;
            /**
             * Disclaimer
             * @default Paper trading simulates fills at the first fresh market quote after each signal, plus configured slippage and fees. Real broker fills, liquidity, queue position and latency differ. No orders are ever sent to an exchange or broker and no real money is involved.
             */
            disclaimer: string;
            /** Equity */
            equity: string;
            /** Error Message */
            error_message: string | null;
            /** Fee Bps */
            fee_bps: string;
            /** Feed Notice */
            feed_notice: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Instrument */
            instrument: string;
            /** Interval */
            interval: string;
            /** Is Synthetic Feed */
            is_synthetic_feed: boolean;
            /** Last Candle Received At */
            last_candle_received_at: string | null;
            /** Last Processed Candle Ts */
            last_processed_candle_ts: string | null;
            /** Last Quote At */
            last_quote_at: string | null;
            /** Last Quote Price */
            last_quote_price: string | null;
            /** Last Tick At */
            last_tick_at: string | null;
            /** Max Quote Age Seconds */
            max_quote_age_seconds: number;
            /** Name */
            name: string;
            /** Net Pnl */
            net_pnl: string;
            /** Params */
            params: {
                [key: string]: number;
            };
            /** Paused At */
            paused_at: string | null;
            pending_order: components["schemas"]["OrderOut"] | null;
            position: components["schemas"]["PositionOut"] | null;
            /** Resumed At */
            resumed_at: string | null;
            /** Return Pct */
            return_pct: string | null;
            /** Slippage Bps */
            slippage_bps: string;
            /** Source Id */
            source_id: string;
            /** Source Name */
            source_name: string;
            /** Started At */
            started_at: string | null;
            /** Starting Capital */
            starting_capital: string;
            stats: components["schemas"]["SessionStatsOut"];
            /** Status */
            status: string;
            /** Stopped At */
            stopped_at: string | null;
            /** Strategy Id */
            strategy_id: string;
            /** Strategy Name */
            strategy_name: string;
            /** Warmup Candles */
            warmup_candles: number | null;
            /** Warmup Start Ts */
            warmup_start_ts: string | null;
        };
        /** PaperSessionSummaryOut */
        PaperSessionSummaryOut: {
            /** Asset Class */
            asset_class: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Data Status */
            data_status: string;
            /** Equity */
            equity: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Instrument */
            instrument: string;
            /** Interval */
            interval: string;
            /** Is Synthetic Feed */
            is_synthetic_feed: boolean;
            /** Last Tick At */
            last_tick_at: string | null;
            /** Name */
            name: string;
            /** Net Pnl */
            net_pnl: string;
            /** Return Pct */
            return_pct: string | null;
            /** Source Id */
            source_id: string;
            /** Source Name */
            source_name: string;
            /** Started At */
            started_at: string | null;
            /** Starting Capital */
            starting_capital: string;
            /** Status */
            status: string;
            /** Stopped At */
            stopped_at: string | null;
            /** Strategy Id */
            strategy_id: string;
            /** Strategy Name */
            strategy_name: string;
        };
        /** ParameterOut */
        ParameterOut: {
            /** Default */
            default: number;
            /** Description */
            description: string;
            /** Label */
            label: string;
            /** Maximum */
            maximum: number | null;
            /** Minimum */
            minimum: number | null;
            /** Name */
            name: string;
            /** Step */
            step: number;
            /** Type */
            type: string;
        };
        /** PasswordChangeRequest */
        PasswordChangeRequest: {
            /** Current Password */
            current_password: string;
            /** New Password */
            new_password: string;
        };
        /** PortfolioPositionOut */
        PortfolioPositionOut: {
            /** Allocation Pct */
            allocation_pct: string | null;
            /** Asset Class */
            asset_class: string;
            /** Average Cost */
            average_cost: string;
            /** Cost Basis */
            cost_basis: string;
            /** Instrument */
            instrument: string;
            /** Mark Price */
            mark_price: string | null;
            /** Mark Ts */
            mark_ts: string | null;
            /** Market Value */
            market_value: string | null;
            /** Opened At */
            opened_at: string | null;
            /** Quantity */
            quantity: string;
            /**
             * Session Id
             * Format: uuid
             */
            session_id: string;
            /** Session Name */
            session_name: string;
            /** Session Status */
            session_status: string;
            /** Unrealized Pct */
            unrealized_pct: string | null;
            /** Unrealized Pnl */
            unrealized_pnl: string | null;
        };
        /** PortfolioSummaryOut */
        PortfolioSummaryOut: {
            /** Active Sessions */
            active_sessions: number;
            /** Allocation */
            allocation: components["schemas"]["AllocationOut"][];
            /**
             * As Of
             * Format: date-time
             */
            as_of: string;
            /** Available Cash */
            available_cash: string;
            /** Completed Trades */
            completed_trades: number;
            /**
             * Epoch Started At
             * Format: date-time
             */
            epoch_started_at: string;
            /** Fees Paid */
            fees_paid: string;
            /** Net Pnl */
            net_pnl: string;
            /** Open Positions */
            open_positions: number;
            /** Realized Pnl */
            realized_pnl: string;
            /** Reserved In Sessions */
            reserved_in_sessions: string;
            /** Return Pct */
            return_pct: string | null;
            /** Starting Balance */
            starting_balance: string;
            /** Total Value */
            total_value: string;
            /** Unrealized Pnl */
            unrealized_pnl: string;
            /** Win Rate Pct */
            win_rate_pct: string | null;
            /** Winning Trades */
            winning_trades: number;
        };
        /** PositionOut */
        PositionOut: {
            /** Average Cost */
            average_cost: string | null;
            /** Cost Basis */
            cost_basis: string;
            /** Instrument */
            instrument: string;
            /** Mark Price */
            mark_price: string | null;
            /** Mark Ts */
            mark_ts: string | null;
            /** Market Value */
            market_value: string | null;
            /** Opened At */
            opened_at: string | null;
            /** Quantity */
            quantity: string;
            /** Realized Pnl */
            realized_pnl: string;
            /** Unrealized Pct */
            unrealized_pct: string | null;
            /** Unrealized Pnl */
            unrealized_pnl: string | null;
        };
        /** ProfileUpdate */
        ProfileUpdate: {
            /** Display Name */
            display_name: string;
        };
        /** ProviderStatusOut */
        ProviderStatusOut: {
            /**
             * Checked At
             * Format: date-time
             */
            checked_at: string;
            /** Latency Ms */
            latency_ms: number | null;
            /** Message */
            message: string;
            /** State */
            state: string;
        };
        /** QuoteOut */
        QuoteOut: {
            /** Age Seconds */
            age_seconds: number;
            /** Ask */
            ask: string | null;
            /** Bid */
            bid: string | null;
            /** Delay Seconds */
            delay_seconds: number;
            /** Feed */
            feed: string;
            /**
             * Freshness
             * @enum {string}
             */
            freshness: "fresh" | "stale";
            /** Instrument */
            instrument: string;
            /** Is Realtime */
            is_realtime: boolean;
            /** Is Synthetic */
            is_synthetic: boolean;
            /** Last */
            last: string | null;
            /** Notice */
            notice: string;
            /** Source */
            source: string;
            /**
             * Ts
             * Format: date-time
             */
            ts: string;
        };
        /** RegisterRequest */
        RegisterRequest: {
            /** Display Name */
            display_name: string;
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
        };
        /**
         * RunStatus
         * @enum {string}
         */
        RunStatus: "queued" | "running" | "completed" | "failed" | "cancelled";
        /** SeriesSpecOut */
        SeriesSpecOut: {
            /** Color */
            color: string;
            /** Key */
            key: string;
            /** Label */
            label: string;
            /** Pane */
            pane: string;
            /** Style */
            style: string;
        };
        /** SessionAccountOut */
        SessionAccountOut: {
            /** Capital Released */
            capital_released: boolean;
            /** Cash */
            cash: string;
            /** Equity */
            equity: string;
            /** Fees Paid */
            fees_paid: string;
            /** Net Pnl */
            net_pnl: string;
            /** Position Value */
            position_value: string;
            /** Realized Pnl */
            realized_pnl: string;
            /** Released At */
            released_at: string | null;
            /** Return Pct */
            return_pct: string | null;
            /** Starting Capital */
            starting_capital: string;
            /** Unrealized Pnl */
            unrealized_pnl: string;
        };
        /** SessionCreate */
        SessionCreate: {
            /**
             * Allocation Pct
             * @default 100
             */
            allocation_pct: number | string;
            /**
             * Fee Bps
             * @default 10
             */
            fee_bps: number | string;
            /** Instrument */
            instrument: string;
            interval: components["schemas"]["Interval"];
            /** Max Quote Age Seconds */
            max_quote_age_seconds?: number | null;
            /** Name */
            name?: string | null;
            /** Params */
            params?: {
                [key: string]: number;
            };
            /**
             * Slippage Bps
             * @default 5
             */
            slippage_bps: number | string;
            /** Source */
            source: string;
            /**
             * Starting Capital
             * @default 10000
             */
            starting_capital: number | string;
            /** Strategy Id */
            strategy_id: string;
        };
        /** SessionStatsOut */
        SessionStatsOut: {
            /** Closed Trades */
            closed_trades: number;
            /** Fills Total */
            fills_total: number;
            /** Orders Total */
            orders_total: number;
            /** Win Rate Pct */
            win_rate_pct: string | null;
            /** Winning Trades */
            winning_trades: number;
        };
        /**
         * SessionStatus
         * @enum {string}
         */
        SessionStatus: "created" | "initializing" | "running" | "paused" | "stopped" | "error";
        /** SettingsUpdate */
        SettingsUpdate: {
            /** Default Allocation Pct */
            default_allocation_pct?: number | string | null;
            /** Default Fee Bps */
            default_fee_bps?: number | string | null;
            /** Default Slippage Bps */
            default_slippage_bps?: number | string | null;
            /** Default Starting Capital */
            default_starting_capital?: number | string | null;
            /** Display Timezone */
            display_timezone?: string | null;
            /** Theme */
            theme?: ("dark" | "light" | "system") | null;
        };
        /** SignalOut */
        SignalOut: {
            /** Reason */
            reason: string;
            /** Side */
            side: string;
            /** Time */
            time: number;
        };
        /** SourceOut */
        SourceOut: {
            /** Asset Classes */
            asset_classes: string[];
            /** Configured */
            configured: boolean;
            /** Data Notice */
            data_notice: string;
            /** Description */
            description: string;
            /** Id */
            id: string;
            /** Intervals */
            intervals: string[];
            /** Is Synthetic */
            is_synthetic: boolean;
            /** Name */
            name: string;
            /** Requires Credentials */
            requires_credentials: boolean;
            status?: components["schemas"]["ProviderStatusOut"] | null;
            /** Supports Historical */
            supports_historical: boolean;
            /** Supports Live */
            supports_live: boolean;
        };
        /** StrategyOut */
        StrategyOut: {
            /** Buy Rule */
            buy_rule: string;
            /** Constraints */
            constraints: components["schemas"]["ConstraintOut"][];
            /** Default Params */
            default_params: {
                [key: string]: number;
            };
            /** Description */
            description: string;
            /** History Bars Default */
            history_bars_default: number;
            /** Id */
            id: string;
            /** Indicators Used */
            indicators_used: string[];
            /** Name */
            name: string;
            /** Objective */
            objective: string;
            /** Parameters */
            parameters: components["schemas"]["ParameterOut"][];
            /** Risks */
            risks: string[];
            /** Sell Rule */
            sell_rule: string;
            /** Series */
            series: components["schemas"]["SeriesSpecOut"][];
            /** Version */
            version: string;
            /** Warmup Bars Default */
            warmup_bars_default: number;
        };
        /** StrategyPreviewOut */
        StrategyPreviewOut: {
            /** Candles */
            candles: components["schemas"]["CandleOut"][];
            /** Indicators */
            indicators: {
                [key: string]: components["schemas"]["TimeValue"][];
            };
            /** Params */
            params: {
                [key: string]: number;
            };
            /** Signals */
            signals: components["schemas"]["SignalOut"][];
            /** Warmup Bars */
            warmup_bars: number;
        };
        /** StrategyPreviewRequest */
        StrategyPreviewRequest: {
            /** Dataset Id */
            dataset_id?: string | null;
            /**
             * End Date
             * Format: date
             */
            end_date: string;
            /** Instrument */
            instrument: string;
            interval: components["schemas"]["Interval"];
            /** Params */
            params?: {
                [key: string]: number;
            };
            /** Source */
            source: string;
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
        };
        /** TimePointOut */
        TimePointOut: {
            /** Time */
            time: number;
            /** Value */
            value: number;
        };
        /**
         * TimeValue
         * @description Chart point: ``time`` is a UTC Unix timestamp in seconds (what lightweight-charts expects).
         */
        TimeValue: {
            /** Time */
            time: number;
            /** Value */
            value: number;
        };
        /** TradeHistoryOut */
        TradeHistoryOut: {
            /** Fee */
            fee: string;
            /**
             * Fill Id
             * Format: uuid
             */
            fill_id: string;
            /**
             * Filled At
             * Format: date-time
             */
            filled_at: string;
            /** Instrument */
            instrument: string;
            /** Notional */
            notional: string;
            /** Price */
            price: string;
            /** Price Source */
            price_source: string;
            /** Quantity */
            quantity: string;
            /** Realized Pnl */
            realized_pnl: string | null;
            /** Side */
            side: string;
            /** Signal */
            signal: string;
            /**
             * Simulation Id
             * Format: uuid
             */
            simulation_id: string;
            /** Simulation Kind */
            simulation_kind: string;
            /** Simulation Name */
            simulation_name: string;
            /** Slippage Cost */
            slippage_cost: string;
            /** Strategy Id */
            strategy_id: string;
            /** Strategy Name */
            strategy_name: string;
        };
        /** TradeOut */
        TradeOut: {
            /** Bars Held */
            bars_held: number | null;
            /**
             * Entry At
             * Format: date-time
             */
            entry_at: string;
            /** Entry Notional */
            entry_notional: string;
            /** Entry Price */
            entry_price: string;
            /**
             * Exit At
             * Format: date-time
             */
            exit_at: string;
            /** Exit Notional */
            exit_notional: string;
            /** Exit Price */
            exit_price: string;
            /** Fees */
            fees: string;
            /** Gross Pnl */
            gross_pnl: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Net Pnl */
            net_pnl: string;
            /** Quantity */
            quantity: string;
            /** Return Pct */
            return_pct: string;
            /** Seq */
            seq: number;
        };
        /** UserOut */
        UserOut: {
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Display Name */
            display_name: string;
            /** Email */
            email: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Last Login At */
            last_login_at: string | null;
        };
        /** UserSettingsOut */
        UserSettingsOut: {
            /** Default Allocation Pct */
            default_allocation_pct: string;
            /** Default Fee Bps */
            default_fee_bps: string;
            /** Default Slippage Bps */
            default_slippage_bps: string;
            /** Default Starting Capital */
            default_starting_capital: string;
            /** Display Timezone */
            display_timezone: string;
            /** Theme */
            theme: string;
        };
        /** VirtualAccountReset */
        VirtualAccountReset: {
            /** Initial Balance */
            initial_balance: number | string;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    login_api_v1_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LoginRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    logout_api_v1_auth_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    me_api_v1_auth_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    refresh_api_v1_auth_refresh_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    register_api_v1_auth_register_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RegisterRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    list_backtests_api_v1_backtests_get: {
        parameters: {
            query?: {
                instrument?: string | null;
                order?: "asc" | "desc";
                page?: number;
                page_size?: number;
                q?: string | null;
                sort?: "created_at" | "name" | "return_pct" | "net_pnl" | "max_drawdown_pct" | "win_rate_pct";
                status?: components["schemas"]["RunStatus"] | null;
                strategy_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PageOut_BacktestSummaryOut_"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    create_backtest_api_v1_backtests_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BacktestCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BacktestCreatedOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_backtest_api_v1_backtests__run_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BacktestDetailOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    delete_api_v1_backtests__run_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    cancel_api_v1_backtests__run_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BacktestDetailOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_chart_api_v1_backtests__run_id__chart_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChartOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_equity_api_v1_backtests__run_id__equity_get: {
        parameters: {
            query?: {
                max_points?: number;
            };
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EquityOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_events_api_v1_backtests__run_id__events_get: {
        parameters: {
            query?: {
                page?: number;
                page_size?: number;
                types?: string[] | null;
            };
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PageOut_EventOut_"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    export_api_v1_backtests__run_id__export__kind__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                kind: "trades.csv" | "round-trips.csv" | "equity.csv" | "metrics.csv" | "summary.json";
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                    "text/csv": unknown;
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_fills_api_v1_backtests__run_id__fills_get: {
        parameters: {
            query?: {
                page?: number;
                page_size?: number;
            };
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PageOut_FillOut_"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_metrics_api_v1_backtests__run_id__metrics_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MetricsOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_orders_api_v1_backtests__run_id__orders_get: {
        parameters: {
            query?: {
                page?: number;
                page_size?: number;
            };
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PageOut_OrderOut_"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_trades_api_v1_backtests__run_id__trades_get: {
        parameters: {
            query?: {
                order?: "asc" | "desc";
                page?: number;
                page_size?: number;
                sort?: "seq" | "entry_at" | "exit_at" | "net_pnl" | "return_pct";
            };
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PageOut_TradeOut_"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    compare_api_v1_backtests_compare_get: {
        parameters: {
            query: {
                ids: string[];
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CompareItemOut"][];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    dashboard_api_v1_dashboard_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DashboardOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    live_api_v1_health_live_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: string;
                    };
                };
            };
        };
    };
    ready_api_v1_health_ready_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    workers_api_v1_health_workers_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    list_instruments_api_v1_instruments_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstrumentOut"][];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_candles_api_v1_market_data_candles_get: {
        parameters: {
            query: {
                dataset_id?: string | null;
                end_date: string;
                instrument: string;
                interval: components["schemas"]["Interval"];
                source: string;
                start_date: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CandlesOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    list_datasets_api_v1_market_data_datasets_get: {
        parameters: {
            query?: {
                instrument?: string | null;
                interval?: components["schemas"]["Interval"] | null;
                source?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    }[];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    delete_dataset_api_v1_market_data_datasets__dataset_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                dataset_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    import_csv_api_v1_market_data_datasets_import_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_csv_api_v1_market_data_datasets_import_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CsvImportOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_quote_api_v1_market_data_quote_get: {
        parameters: {
            query: {
                instrument: string;
                source: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuoteOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    list_sources_api_v1_market_data_sources_get: {
        parameters: {
            query?: {
                include_status?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SourceOut"][];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    change_password_api_v1_me_password_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PasswordChangeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    update_profile_api_v1_me_profile_patch: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProfileUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_settings__api_v1_me_settings_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserSettingsOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    update_settings_api_v1_me_settings_patch: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SettingsUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserSettingsOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    reset_virtual_account_api_v1_me_virtual_account_reset_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VirtualAccountReset"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: string;
                    };
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    list_sessions_api_v1_paper_sessions_get: {
        parameters: {
            query?: {
                status?: components["schemas"]["SessionStatus"] | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaperSessionSummaryOut"][];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    create_session_api_v1_paper_sessions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SessionCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaperSessionDetailOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_session_api_v1_paper_sessions__session_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaperSessionDetailOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    chart_api_v1_paper_sessions__session_id__chart_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChartOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    equity_api_v1_paper_sessions__session_id__equity_get: {
        parameters: {
            query?: {
                max_points?: number;
            };
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EquityOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    events_api_v1_paper_sessions__session_id__events_get: {
        parameters: {
            query?: {
                page?: number;
                page_size?: number;
            };
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PageOut_EventOut_"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    fills_api_v1_paper_sessions__session_id__fills_get: {
        parameters: {
            query?: {
                page?: number;
                page_size?: number;
            };
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PageOut_FillOut_"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    orders_api_v1_paper_sessions__session_id__orders_get: {
        parameters: {
            query?: {
                page?: number;
                page_size?: number;
            };
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PageOut_OrderOut_"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    pause_api_v1_paper_sessions__session_id__pause_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaperSessionDetailOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    resume_api_v1_paper_sessions__session_id__resume_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaperSessionDetailOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    start_api_v1_paper_sessions__session_id__start_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaperSessionDetailOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    stop_api_v1_paper_sessions__session_id__stop_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PaperSessionDetailOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    stream_api_v1_paper_sessions__session_id__stream_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": unknown;
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    trades_api_v1_paper_sessions__session_id__trades_get: {
        parameters: {
            query?: {
                order?: "asc" | "desc";
                page?: number;
                page_size?: number;
                sort?: "seq" | "entry_at" | "exit_at" | "net_pnl" | "return_pct";
            };
            header?: never;
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PageOut_TradeOut_"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    equity_api_v1_portfolio_equity_get: {
        parameters: {
            query?: {
                max_points?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TimePointOut"][];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    ledger_api_v1_portfolio_ledger_get: {
        parameters: {
            query?: {
                page?: number;
                page_size?: number;
                scope?: "all" | "main" | "sessions";
                type?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PageOut_LedgerEntryOut_"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    positions_api_v1_portfolio_positions_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PortfolioPositionOut"][];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    summary_api_v1_portfolio_summary_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PortfolioSummaryOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    list_strategies_api_v1_strategies_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StrategyOut"][];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_strategy_api_v1_strategies__strategy_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                strategy_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StrategyOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    preview_api_v1_strategies__strategy_id__preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                strategy_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StrategyPreviewRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StrategyPreviewOut"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    trades_api_v1_trades_get: {
        parameters: {
            query?: {
                end_date?: string | null;
                instrument?: string | null;
                kind?: ("backtest" | "paper") | null;
                order?: "asc" | "desc";
                page?: number;
                page_size?: number;
                q?: string | null;
                side?: ("buy" | "sell") | null;
                sort?: "filled_at" | "price" | "quantity" | "notional" | "fee" | "realized_pnl" | "instrument";
                start_date?: string | null;
                strategy_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PageOut_TradeHistoryOut_"];
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    export_trades_api_v1_trades_export_csv_get: {
        parameters: {
            query?: {
                end_date?: string | null;
                instrument?: string | null;
                kind?: ("backtest" | "paper") | null;
                order?: "asc" | "desc";
                q?: string | null;
                side?: ("buy" | "sell") | null;
                sort?: "filled_at" | "price" | "quantity" | "notional" | "fee" | "realized_pnl" | "instrument";
                start_date?: string | null;
                strategy_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/csv": unknown;
                };
            };
            /** @description Authentication required */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description CSRF token missing/invalid or forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not found (or not owned by the current user) */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
}
