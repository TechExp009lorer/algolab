# AlgoLab architecture

AlgoLab is a **modular monolith**: one Python package (`algolab`, in `services/api`) holds the domain
model, the trading engine, the HTTP API and the Celery tasks, and the same container image runs in
several **process roles**. The web app (`apps/web`) is a Next.js server that renders the UI and
proxies `/api/*` to the backend. Simulations never send orders anywhere: market-data providers are
read-only clients, and every order, fill and balance is a row in PostgreSQL.

Related documents: [STRATEGIES.md](STRATEGIES.md) (indicator formulas and signal rules),
[ACCOUNTING.md](ACCOUNTING.md) (money, rounding, P&L identities), [METRICS.md](METRICS.md)
(performance statistics).

## 1. Services and process roles

```mermaid
flowchart LR
    B[Browser] -- "HTTPS · cookies" --> W["web<br/>Next.js :3100<br/>pages + /api proxy"]
    W -- "/api/v1/*" --> A["api<br/>FastAPI :8000"]
    A --> P[(PostgreSQL)]
    A --> R[(Redis)]
    A -- "SSE (Redis pub/sub)" --> W
    S["scheduler<br/>celery beat"] -- "periodic tasks" --> R
    R -- "queues: backtests, default" --> WK["worker<br/>Celery"]
    R -- "queues: paper, marketdata" --> PW["paper-worker<br/>Celery"]
    WK --> P
    PW --> P
    PW -- "publish updates" --> R
    PW -. "read-only market data" .-> CB[Coinbase Exchange API]
    PW -. "read-only market data" .-> AL[Alpaca Market Data API]
    A -. "read-only market data" .-> CB
    A -. "read-only market data" .-> AL
```

| Role (`algolab-entrypoint <role>`) | Compose service | Responsibility |
|---|---|---|
| `api` | `api` | FastAPI over uvicorn (`API_WORKERS` processes): auth, validation, queries, exports, SSE |
| `worker` | `worker` | Celery queues `backtests` (CPU-bound simulations) and `default` (snapshots, cleanup) |
| `paper-worker` | `paper-worker` | Celery queues `paper` (live session ticks) and `marketdata` (provider health) |
| `scheduler` | `scheduler` | Celery beat: *only schedules* work (paper ticks, provider checks, snapshots, cleanup) |
| `migrate` | `migrate` (one-shot) | `alembic upgrade head` + idempotent seed of reference data and DEMO DATA |
| — | `web` | Next.js standalone server: UI, optimistic route protection, same-origin `/api` proxy |
| — | `postgres` | System of record (PostgreSQL 17) |
| — | `redis` | Celery broker, rate-limit counters, provider-status cache, live-update pub/sub |

Backtests and paper ticks run in separate worker pools, so a long backtest cannot delay live
sessions. Each pool can be scaled independently (`docker compose up --scale worker=3`).

### Periodic jobs (`celery beat`)

| Task | Queue | Every | Purpose |
|---|---|---|---|
| `algolab.paper.dispatch_ticks` | paper | `PAPER_TICK_SECONDS` (15 s) | Enqueue one tick per *due* running session (Redis in-flight guard prevents queue flooding) |
| `algolab.marketdata.refresh_provider_status` | marketdata | 60 s | Probe providers; cache status in Redis for the UI |
| `algolab.maintenance.snapshot_portfolios` | default | 300 s | Portfolio value snapshots for the dashboard/portfolio curves |
| `algolab.maintenance.cleanup` | default | 3600 s | Fail orphaned backtests (worker died), purge expired login sessions |

The scheduler runs `HeartbeatScheduler`, which touches a heartbeat file on every loop (at most 30 s
apart); its container healthcheck (`python -m algolab.cli scheduler-health`) fails if the loop stalls.

## 2. Repository layout

```
apps/web/                 Next.js 16 App Router frontend (TypeScript strict, Tailwind, shadcn/ui)
packages/shared/          OpenAPI schema + generated TypeScript API types (npm run generate:api-types)
services/api/             Python package `algolab` (API + engine + workers), Alembic, tests, Dockerfile
services/worker/          Container entrypoint selecting the process role
infrastructure/postgres/  Init script (creates the separate algolab_test database)
tests/e2e/                Playwright end-to-end suite
scripts/                  Tooling (API type generation)
docs/                     This document and the domain references
```

### Backend package (`services/api/src/algolab`)

| Package | Contents | I/O? |
|---|---|---|
| `domain/` | Enums, intervals, immutable value objects (`Candle`, `Quote`, `InstrumentSpec`), Decimal helpers | none |
| `strategies/` | Streaming indicators, the `Strategy` interface, SMA / RSI / MACD strategies, registry | none |
| `engine/` | Portfolio accounting, order decisions and simulated execution, backtest loop, metrics | none |
| `marketdata/` | Providers (Coinbase, Alpaca, DEMO DATA, CSV, simulated feed), HTTP client, validation, NYSE calendar | network / files |
| `models/`, `db/` | SQLAlchemy 2 ORM models, engine/session management | database |
| `services/` | Application services: auth, market-data cache, backtests, paper trading, portfolio, ledger, seeding | database / Redis |
| `api/` | FastAPI app, routers, request/response schemas, error mapping, dependencies | HTTP |
| `worker/` | Celery app, beat schedule, task wrappers around the services | broker |

The engine and strategies are pure and deterministic; they are tested without a database. The
services layer is the only place that combines them with persistence.

## 3. Data flows

### 3.1 Historical backtest

1. `POST /api/v1/backtests` validates the request (strategy parameters through the strategy's own
   pydantic model, date range, capital, costs), resolves the dataset (provider cache, DEMO DATA
   fixture or the user's CSV import) and estimates the candle count against `BACKTEST_MAX_CANDLES`.
2. A `simulation_runs` row is created with status `queued` together with its virtual account, and
   the task is enqueued on `backtests` (or run in-process when `TASK_EXECUTION_MODE=inline`).
3. The worker loads the candles (fetching only *missing* ranges from a provider and caching them),
   fingerprints them (SHA-256), prepends warm-up history and runs the pure engine
   (`engine/backtest.py`) under `BACKTEST_TIMEOUT_SECONDS`.
4. Orders, fills, round trips, equity snapshots, events and metrics are written in one transaction;
   the run becomes `completed` (or `failed` with a user-facing message, or `cancelled`).
5. The UI polls the run while it is queued/running, then loads `/chart`, `/equity`, `/trades`,
   `/fills`, `/orders`, `/events` and `/metrics`. Exports are generated from the persisted rows.

Redelivery of a backtest task is a no-op once the run has left `queued`; runs whose worker died are
marked `failed` by the hourly cleanup.

### 3.2 Live paper-trading session

1. **Create**: virtual capital is transferred from the user's main virtual account into a new
   session account through the ledger (`virtual_cash_transactions`).
2. **Start**: status `initializing`; the first tick loads warm-up history so indicators are valid
   before the first live candle; then `running`.
3. **Tick** (`paper-worker`, one DB transaction per session, row lock `FOR UPDATE SKIP LOCKED`):
   fetch newly *completed* candles → feed the same strategy class used by backtests → turn timely
   signals into market orders → fill pending orders at the first fresh quote after the signal →
   mark to market → persist the strategy state → publish an update on Redis.
4. **Updates**: `GET /paper-sessions/{id}/stream` relays Redis pub/sub messages as Server-Sent Events
   (bounded by `SSE_MAX_STREAM_SECONDS`; `EventSource` reconnects). The UI also polls, so a lost
   message only delays a refresh.
5. **Pause/resume** keep the position; candles that close while paused are processed on resume but
   their signals are recorded as *skipped* (no trades from stale information).
6. **Stop** cancels pending orders, liquidates an open position at the next eligible quote, then
   returns the session's cash to the main account (`capital_released_at`).

Details and guarantees: module docstring of `services/paper.py`, README → "Paper-trading limitations".

### 3.3 Market data

```
provider (Coinbase / Alpaca / DEMO / CSV / simulated)
   → normalize (UTC bar start, Decimal OHLCV)
   → validate (alignment, ordering, duplicates, OHLC relations, volume, gaps)   ← gaps reported, never filled
   → cache (historical_candles + market_data_coverage, per dataset)
   → reuse by backtests, live sessions, charts and strategy previews
```

* Datasets are explicit and labeled: `provider_cache` (real data), `demo_fixture` (**DEMO DATA**,
  synthetic, checksummed fixtures), `csv_import` (private to the uploader). Live sessions may only use
  providers with live quotes, so they can never silently fall back to synthetic data.
* The *simulated feed* is a deterministic synthetic live source for exercising the paper-trading
  pipeline; it is labeled "Simulated feed" everywhere and can be disabled (`ENABLE_SIMULATED_FEED`).
* Very recent ranges are never marked as covered, so a provider's publication delay cannot leave a
  permanent hole in the cache.

### 3.4 Authentication and requests

* The browser only talks to the web origin. `apps/web/src/app/api/[...path]/route.ts` forwards
  `/api/*` to `API_INTERNAL_URL` (streaming bodies, `Set-Cookie` passthrough, `X-Forwarded-*`), so
  cookies are first-party and no API secret or token is exposed to client JavaScript.
* `apps/web/src/proxy.ts` (Next.js 16 "proxy", formerly middleware) redirects based on the
  *presence* of the session cookie only; the API authenticates and authorizes every request.
* Sessions: random 256-bit token in an HttpOnly `SameSite=Lax` cookie (`Secure` in production);
  only its SHA-256 hash is stored. CSRF: state-changing requests must send `X-CSRF-Token` equal to an
  HMAC of the session hash, delivered in the readable `algolab_csrf` cookie.
* Every query that loads a user resource filters by the owner; another user's id yields 404.

## 4. Data model

| Area | Tables |
|---|---|
| Users | `users`, `user_sessions` (hashed tokens, expiry, idle timeout), `user_settings` (simulation defaults) |
| Reference | `instruments` (increments, minimums), `market_data_sources`, `strategies` (definitions) |
| Market data | `market_datasets`, `historical_candles` (NUMERIC OHLCV, PK dataset + ts), `market_data_coverage` |
| Simulations | `simulation_runs` (backtests), `paper_trading_sessions`, `simulation_parameters`, `simulation_metrics` |
| Ledger | `virtual_accounts` (main / backtest / paper), `virtual_cash_transactions`, `virtual_positions`, `simulated_orders`, `simulated_fills`, `completed_trades`, `equity_snapshots`, `simulation_events` |

Conventions: UUID primary keys, `timestamptz` everywhere (UTC), money and quantities as
`NUMERIC(30,10)`, enumerations as `VARCHAR` + `CHECK` constraints (cheap to extend), one Alembic
migration chain (`services/api/migrations`). CI verifies `upgrade → check → downgrade base → upgrade`.

Integrity is enforced in the database, not only in code:

* `CHECK (cash_balance >= 0)` — an account can never be overdrawn;
* unique `(account_id, seq)` on orders, fills and trades; unique `simulated_fills.order_id` — one fill per order;
* unique `simulated_orders.idempotency_key` (`paper:<session>:<decision candle>:<side>`);
* partial unique indexes: at most one `pending` order per account, exactly one `main` account per user;
* unique `equity_snapshots (account_id, ts)`; unique `virtual_positions (account_id, instrument_id)`.

## 5. Reliability

| Concern | Mechanism |
|---|---|
| Duplicate work | Idempotency keys + unique constraints; task redelivery is a no-op; in-flight guard per session |
| Concurrent workers | `SELECT … FOR UPDATE SKIP LOCKED` on the session row for the whole tick |
| Restarts | Strategy state, last processed candle and pending orders are persisted every tick |
| Provider failures | Token-bucket throttling, bounded exponential backoff honoring `Retry-After`, no retry on 4xx/auth; auth errors move a session to `error`, transient ones are retried next tick |
| Stale data | Quotes older than the session's limit, or older than the signal, are never used; the session reports `stale` / `market_closed` |
| Long jobs | `BACKTEST_TIMEOUT_SECONDS`, `BACKTEST_MAX_CANDLES`, cancellation endpoint, orphan cleanup |
| Health | `/health/live` (process), `/health/ready` (DB, migrations at head, Redis), `/health/workers` (Celery ping per queue); container healthchecks for every long-running service |
| Observability | JSON logs with `request_id` (honors/returns `X-Request-ID`), access logs with duration, structured error bodies `{error: {code, message, details}, request_id}` |

## 6. Frontend

* **Next.js 16 App Router** with Cache Components and Partial Prefetching; route groups `(auth)`
  (login, register) and `(app)` (dashboard, strategies, backtests, paper, portfolio, trades,
  market-data, settings). Pages are client-data-driven; the static shell renders instantly.
* **TanStack Query** for server state (polling while runs are queued/running, `keepPreviousData` for
  paginated tables); a 401 anywhere invalidates the `me` query, which redirects to `/login`.
* **React Hook Form + Zod**: strategy parameter schemas are built at runtime from the API's parameter
  specs, so client validation and server validation share one definition.
* **Charts**: TradingView Lightweight Charts v5 (candles, volume, indicator panes, fill markers) and
  Recharts 3 (equity, drawdown, distributions), loaded lazily with `next/dynamic`.
* **Types**: `packages/shared/src/api.ts` is generated from the backend's OpenAPI schema; CI fails if
  it is out of date.
