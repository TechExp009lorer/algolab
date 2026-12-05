# AlgoLab — Algorithmic Trading Simulator

> **For educational and simulation purposes only. No real money is involved. Past performance does
> not guarantee future results.** AlgoLab has no brokerage connection, no order routing, no deposits
> or withdrawals. Market-data providers are used read-only; every order and fill is simulated.

AlgoLab lets you test rule-based trading strategies on historical data, compare them with
buy-and-hold, and run them forward on live market data with virtual money.

**Contents:**
[1 Overview](#1-product-overview) ·
[2 Stack](#2-technology-stack) ·
[3 Architecture](#3-architecture) ·
[4 Prerequisites](#4-prerequisites) ·
[5 Environment](#5-environment-variables) ·
[6 Local setup](#6-local-setup) ·
[7 Docker](#7-docker-setup) ·
[8 Migrations](#8-database-migrations) ·
[9 Demo data](#9-demo-data) ·
[10 Providers](#10-market-data-providers) ·
[11–13 Running processes](#11-starting-the-frontend) ·
[14 Tests](#14-running-the-automated-tests) ·
[15 Complete system](#15-running-the-complete-system) ·
[16 Strategies](#16-the-three-strategies) ·
[17 Backtest assumptions](#17-backtesting-execution-assumptions) ·
[18 Paper trading](#18-paper-trading-limitations) ·
[19 API docs](#19-api-documentation) ·
[20 Security](#20-security-and-production-deployment) ·
[21 Known limitations](#21-known-limitations) ·
[22 Troubleshooting](#22-troubleshooting) ·
[Requirements status](#requirements-status)

---

## 1. Product overview

| Area | What you can do |
|---|---|
| **Strategy Explorer** | Read how each strategy works (rules, indicators, risks), tune parameters with validation, preview indicators and signals on real or demo data |
| **Backtesting Studio** | Pick a strategy, instrument (BTC-USD, ETH-USD, AAPL, MSFT, NVDA, TSLA, AMZN), data source, interval and date range; set capital, allocation, fees and slippage; run it in the background |
| **Backtest Results** | Candlestick chart with indicator panes and markers for every *executed* fill, equity vs buy-and-hold, drawdown, return distribution, metrics, orders / fills / round trips / event log, CSV + JSON exports |
| **Compare** | Put 2–6 completed backtests side by side (metrics and normalized equity curves) |
| **Live Paper Trading** | Run a strategy forward on live Coinbase (crypto) or Alpaca (US equities) data with virtual money: create, start, pause, resume, stop; live chart, positions, orders, fills and events via Server-Sent Events |
| **Portfolio** | Virtual balance ($100,000 by default) that funds paper sessions; allocation, open positions, ledger, P&L |
| **Trade History** | Every simulated execution across backtests and sessions: search, filter, sort, paginate, export CSV |
| **Market Data** | Provider status, cached datasets with quality reports, CSV import of your own OHLCV data |
| **Dashboard / Settings** | Portfolio summary and recent activity; profile, password, simulation defaults, balance reset |

Data is always labeled with its origin: real provider data, **DEMO DATA** (synthetic, offline,
checksummed fixtures) or **Simulated feed** (a deterministic synthetic live source for testing).
Nothing is silently substituted.

## 2. Technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16.4 (App Router, Cache Components), React 19.3, TypeScript 5.9 (strict), Tailwind CSS 4, shadcn/ui (Radix), Lucide icons, TradingView Lightweight Charts 5.2, Recharts 3, TanStack Query 5, React Hook Form 7 + Zod 4 |
| Backend | Python 3.13, FastAPI 0.143, Pydantic 2, SQLAlchemy 2.1, Alembic, psycopg 3, NumPy 2.5, pandas 3, `Decimal` for all money |
| Data / jobs | PostgreSQL 17, Redis 7, Celery 5.6 (separate worker pools + beat scheduler) |
| Testing | Pytest 9 (+ coverage), Vitest 5 + React Testing Library, Playwright 1.64 |
| Tooling | uv (Python), npm workspaces, Ruff, mypy (strict), ESLint 9, Docker / Docker Compose, GitHub Actions |

## 3. Architecture

A modular monolith: one Python package (`services/api/src/algolab`) contains the domain model, the
pure trading engine, the API and the Celery tasks; the same image runs as `api`, `worker`,
`paper-worker`, `scheduler` and `migrate`. The Next.js server renders the UI and proxies `/api/*` to
the API so the browser only ever talks to one origin.

```
Browser ──▶ web (Next.js :3100) ──/api/*──▶ api (FastAPI :8000) ──▶ PostgreSQL
                                               │   ▲  SSE              ▲
                                               ▼   │                   │
scheduler (celery beat) ──▶ Redis (broker, pub/sub, rate limits) ──▶ worker        (backtests)
                                                                └──▶ paper-worker  (live sessions, market data)
                                              read-only market data: Coinbase · Alpaca
```

Full description — services, data flows, data model, integrity constraints, reliability —
in **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**. Domain references:
[docs/STRATEGIES.md](docs/STRATEGIES.md) · [docs/ACCOUNTING.md](docs/ACCOUNTING.md) ·
[docs/METRICS.md](docs/METRICS.md).

```
apps/web/            Next.js frontend            services/api/      Python package, Alembic, tests
packages/shared/     generated API types         services/worker/   container entrypoint (process roles)
tests/e2e/           Playwright suite            infrastructure/    Postgres init (test database)
docs/                architecture + references   .github/workflows/ CI
```

## 4. Prerequisites

| Tool | Version | Needed for |
|---|---|---|
| Docker Engine + Compose v2 | Compose ≥ 2.20 | Full stack, or just Postgres/Redis for local development |
| Node.js + npm | Node ≥ 22.12 | Frontend, Playwright |
| [uv](https://docs.astral.sh/uv/) | recent (0.13.1 used) | Python 3.13 environment (uv downloads Python 3.13 if missing) |
| make | any | Convenience targets (`make help`) — optional |

Internet access is needed for live Coinbase/Alpaca data. Backtests on DEMO DATA, CSV imports and the
simulated feed work offline.

## 5. Environment variables

All configuration comes from environment variables. **[.env.example](.env.example)** lists every
variable with its default and an explanation. Copy it to `.env` in the repository root:

```bash
cp .env.example .env
```

Docker Compose reads `.env` automatically; the Makefile exports it for locally-run processes. The
defaults work for local development as-is. The most important ones:

| Variable | Default | Notes |
|---|---|---|
| `ENVIRONMENT` | `development` | `production` refuses to start with a weak `SECRET_KEY`, `COOKIE_SECURE=false` or wildcard CORS |
| `SECRET_KEY` | dev placeholder | Signs CSRF tokens. **Set a random ≥ 32-char value in production** |
| `COOKIE_SECURE` | `false` | `true` whenever served over HTTPS |
| `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL` | localhost:5544 / :6390 | For local processes; Compose sets container URLs itself |
| `API_INTERNAL_URL` | `http://localhost:8000` | Where the web server proxies `/api/*` (`http://api:8000` in Compose) |
| `TASK_EXECUTION_MODE` | `celery` | `inline` runs backtests inside the API process (tests / no Redis) |
| `ALPACA_API_KEY_ID`, `ALPACA_API_SECRET_KEY` | empty | Enable US-equity market data (see §10) |
| `PAPER_TICK_SECONDS` | `15` | How often live sessions are processed |
| `RISK_FREE_RATE_ANNUAL` | `0` | Used by the Sharpe ratio |
| `ENABLE_SIMULATED_FEED` | `true` | Offer the labeled synthetic live feed |

Never commit `.env` (it is git-ignored). Provider keys are read only by the backend and never sent
to the browser.

## 6. Local setup

Run the infrastructure in Docker and the application processes on your machine (hot reload):

```bash
cp .env.example .env
make setup          # uv sync (Python 3.13 + locked deps), npm ci, Playwright Chromium
make infra          # Postgres on :5544, Redis on :6390 (docker compose up -d postgres redis)
make migrate        # alembic upgrade head + seed instruments, strategies and DEMO DATA (idempotent)
```

Then start the processes, each in its own terminal (§11–13):

```bash
make dev-api        # http://localhost:8000/api/v1/docs
make dev-worker     # Celery worker (all queues)
make dev-scheduler  # Celery beat (paper-trading ticks, provider checks, snapshots)
make dev-web        # http://localhost:3100
```

Without make, the equivalent commands are in the [Makefile](Makefile) (`set -a; . ./.env; set +a`
exports the configuration, then e.g. `cd services/api && .venv/bin/uvicorn algolab.api.app:app --reload`).

## 7. Docker setup

The whole stack — Postgres, Redis, migrations, API, both worker pools, scheduler and web — runs
with one command:

```bash
cp .env.example .env            # optional; defaults are built in
docker compose up -d --build --wait
open http://localhost:3100       # or xdg-open / your browser
```

`--wait` returns once every service reports healthy (`migrate` runs once and exits 0).

| Service | Port | Image / role |
|---|---|---|
| `web` | 3100 | `algolab-web` — Next.js standalone server |
| `api` | 8000 | `algolab-backend` → `api` |
| `worker` | — | `algolab-backend` → `worker` (queues `backtests`, `default`) |
| `paper-worker` | — | `algolab-backend` → `paper-worker` (queues `paper`, `marketdata`) |
| `scheduler` | — | `algolab-backend` → `scheduler` (celery beat, heartbeat healthcheck) |
| `migrate` | — | `algolab-backend` → `migrate` (one-shot) |
| `postgres` | 5544 | PostgreSQL 17, volume `pgdata` |
| `redis` | 6390 | Redis 7 (AOF), volume `redisdata` |

Useful commands: `make ps`, `make logs`, `docker compose logs -f paper-worker`,
`docker compose up -d --scale worker=3`, `make down` (keeps data). `docker compose down -v` also
**deletes the database volume** — only do that if you want to lose all data.

Ports can be changed in `.env` (`WEB_HOST_PORT`, `API_HOST_PORT`, `POSTGRES_HOST_PORT`,
`REDIS_HOST_PORT`).

## 8. Database migrations

Schema changes are Alembic migrations in `services/api/migrations/versions`.

```bash
make migrate                                   # upgrade to head + idempotent seed
cd services/api
.venv/bin/alembic current                      # applied revision
.venv/bin/alembic check                        # fails if models and migrations differ
.venv/bin/alembic revision --autogenerate -m "describe change"   # after changing models
.venv/bin/alembic downgrade -1                 # roll back one revision
```

In Docker, the `migrate` service applies migrations before the API and workers start
(`docker compose run --rm migrate` re-runs it), and the API only starts after it succeeded. The
readiness probe (`/api/v1/health/ready`) fails until migrations have been applied and reports the
current revision. Migrations never drop user data on upgrade; CI verifies
`upgrade → check → downgrade base → upgrade` on an empty database.

## 9. Demo data

`make migrate` (or the `migrate` container) loads the **DEMO DATA** fixtures from
`services/api/src/algolab/marketdata/fixtures/v1/`:

| Instruments | Daily candles | Hourly candles |
|---|---|---|
| BTC-USD, ETH-USD | 2021-01-01 → 2025-12-31 (1,826 each) | 2025-07-01 → 2025-12-31 (4,416 each) |
| AAPL, MSFT, NVDA, TSLA, AMZN | 2021-01-04 → 2025-12-31 (1,255 trading days each) | 2025-07-01 → 2025-12-31, regular session (887 each) |

The prices are **synthetic** (a deterministic regime-switching random walk with realistic trends,
volatility clusters, overnight gaps and volume patterns), not real market history. They are labeled
"DEMO DATA" in every selector, chart and result, contain enough movement to trigger both buys and
sells for all three strategies, and are verified against SHA-256 checksums in `manifest.json` on
load. They never provide live quotes, so a live session cannot fall back to them.

Regenerating (`make demo-data`) is only needed when changing the generator; publish the result as a
new fixture version so existing backtests stay reproducible.

You can also import your own data on **Market Data → Import CSV** (header `timestamp,open,high,low,close[,volume]`;
ISO-8601, date or epoch timestamps; UTC). Invalid rows are rejected and reported, gaps are reported,
nothing is filled in. Imported datasets are private to your account.

## 10. Market-data providers

| Source | Instruments | Intervals | Credentials | Live quotes |
|---|---|---|---|---|
| **Coinbase Exchange** (public API) | BTC-USD, ETH-USD | 1m, 5m, 15m, 1h, 6h, 1d | none | best bid/ask (`/ticker`) |
| **Alpaca Market Data v2** | AAPL, MSFT, NVDA, TSLA, AMZN | 1m, 5m, 15m, 1h, 1d | API key + secret | latest quote (IEX real-time on the free plan) |
| **DEMO DATA** | all seven | 1h, 1d | none | — (historical only) |
| **CSV import** | any seeded instrument | your interval | none | — |
| **Simulated feed** | BTC-USD, ETH-USD | 1m, 5m, 15m, 1h | none | synthetic, labeled |

**Coinbase** needs no setup. Requests are throttled to `COINBASE_REQUESTS_PER_SECOND` (default 5,
below the public limit of 10/s) and retried with backoff on 429/5xx.

**Alpaca** (US equities) — free keys work for market data:

1. Create an account at <https://alpaca.markets> and generate API keys (the paper-trading account's
   keys are fine; AlgoLab only reads market data).
2. Put them in `.env`:
   ```bash
   ALPACA_API_KEY_ID=your-key-id
   ALPACA_API_SECRET_KEY=your-secret
   ALPACA_SUBSCRIPTION=basic        # or algo_trader_plus
   ```
3. Restart the backend (`docker compose up -d` recreates the containers; or restart `make dev-*`).
   **Market Data** then shows Alpaca as configured.

Entitlements handled explicitly: on the free *Basic* plan, real-time quotes come from the IEX venue
only (labeled "IEX"); SIP historical bars exclude the most recent 15 minutes (requests are clamped);
200 requests/minute (client limit `ALPACA_REQUESTS_PER_MINUTE=180`). Bars are split-adjusted by
default (`ALPACA_ADJUSTMENT`). Without keys, equity backtests still work on DEMO DATA or CSV
imports, and Alpaca options are shown as "not configured" — never replaced by other data.

Fetched candles are validated and cached in Postgres per dataset; later runs only fetch missing
ranges.

## 11. Starting the frontend

```bash
make dev-web                          # next dev on http://localhost:3100
# production mode:
npm run build -w @algolab/web && npm run start -w @algolab/web
```

The web server needs `API_INTERNAL_URL` (default `http://localhost:8000`) to reach the API.

## 12. Starting the API

```bash
make dev-api                          # uvicorn with --reload on :8000
# or: cd services/api && .venv/bin/uvicorn algolab.api.app:app --port 8000
```

Health: `GET /api/v1/health/live`, `/api/v1/health/ready` (database reachable and migrated, Redis),
`/api/v1/health/workers` (which Celery queues are consumed).

## 13. Starting background workers and schedulers

```bash
make dev-worker                       # one worker consuming backtests, paper, marketdata, default
make dev-scheduler                    # celery beat
```

In production, run the pools separately (as Docker Compose does):

```bash
algolab-entrypoint worker             # -Q backtests,default
algolab-entrypoint paper-worker       # -Q paper,marketdata
algolab-entrypoint scheduler          # exactly ONE beat instance
```

Without a worker, backtests stay *queued* (or set `TASK_EXECUTION_MODE=inline` to run them in the
API process). Live paper trading always needs a worker **and** the scheduler.

## 14. Running the automated tests

| Suite | Command | Needs |
|---|---|---|
| Backend unit + integration (Pytest, coverage) | `make test-api` | `make infra` (uses the separate `algolab_test` database and Redis db 15) |
| Frontend unit/component (Vitest + RTL) | `make test-web` | — |
| Lint + types (Ruff, mypy strict, ESLint, tsc) | `make lint` | — |
| Production build | `make build-web` | — |
| End-to-end (Playwright, Chromium) | `make test-e2e` | a running stack on `E2E_BASE_URL` (default `http://localhost:3100`) |
| API contract | `npm run generate:api-types && git diff --exit-code packages/shared` | Python env |
| Live provider checks (opt-in) | `make test-network` | internet access |

Integration tests are skipped unless `TEST_DATABASE_URL` is set (the Makefile sets it). They never
touch the development database. Checks against the real provider APIs are opt-in:
`make test-network` (Coinbase always; Alpaca when its keys are in `.env`). E2E tests register their
own users; run them against a development stack, not production.

CI (`.github/workflows/ci.yml`) runs: backend lint/types/migrations/tests (coverage ≥ 85 %),
frontend lint/types/tests/build, API-type drift check, and the Playwright suite against the Docker
Compose stack.

## 15. Running the complete system

```bash
docker compose up -d --build --wait     # or the local setup from §6
```

Then, at <http://localhost:3100> (this is the scenario `tests/e2e/specs/demo-flow.spec.ts` automates):

1. **Create an account** (any email; password of at least 10 characters with a letter and a digit) — you get a virtual
   $100,000 balance.
2. **Strategies** → *Moving Average Crossover* → **Backtest this strategy**.
3. Instrument **BTC-USD**, data source **Demo data** (labeled DEMO DATA), interval **1 day**, range
   **2022-01-01 → 2024-12-31**, starting capital **$10,000** → **Run backtest**.
4. The results page shows *Queued → Running → Completed*. Inspect net P&L, win rate, max drawdown,
   Sharpe and buy-and-hold; the chart shows a ▲/▼ marker for every executed fill (hover for details);
   tabs list fills, orders, round trips and the event log.
5. **Export** → `trades.csv` (one row per fill), `round-trips.csv`, `equity.csv`, `metrics.csv`,
   `summary.json`.
6. **Trade History** lists the same executions (search, filter, sort, export).
7. Refresh the browser and reopen the backtest from **Backtests** — everything is persisted.
8. Repeat with *RSI Mean Reversion* and *MACD Crossover* (RSI and MACD panes appear under the chart).
9. **Paper Trading** → BTC-USD, live market data **Coinbase** (real) or **Simulated feed**, 1m →
   *Create session* (starts immediately by default). After the warm-up the session processes each
   completed candle. Pause, resume and stop it (stopping liquidates an open position and returns the
   capital to the portfolio).

## 16. The three strategies

| Strategy | Defaults | BUY (at a completed candle's close) | SELL (entire position) |
|---|---|---|---|
| **Moving Average Crossover** `sma_crossover` | fast SMA 20, slow SMA 50 | fast SMA crosses above slow SMA | fast SMA crosses below slow SMA |
| **RSI Mean Reversion** `rsi_reversion` | RSI 14 (Wilder), oversold 30, overbought 70 | RSI crosses up out of oversold (prev < 30 ≤ now) | RSI crosses down out of overbought (prev > 70 ≥ now) |
| **MACD Crossover** `macd_crossover` | EMA 12 / 26, signal 9 | MACD line crosses above signal (histogram turns positive) | MACD line crosses below signal |

All strategies consume completed candles only, emit no signal before their warm-up is complete,
never repeat a signal for the same crossing, and run the identical code in backtests and live
sessions. Positions are long-only with a single entry; each BUY uses `allocation_pct` (default 100 %)
of available cash. Formulas, warm-up rules, parameter ranges and risks:
**[docs/STRATEGIES.md](docs/STRATEGIES.md)**.

## 17. Backtesting execution assumptions

* **Signals at the close, fills at the next open.** A signal from candle *t* fills at the open of
  candle *t+1* — never at the close that produced it (no lookahead). Markers sit on the fill candle.
* **Costs:** fee (default 10 bps of notional) and adverse slippage (default 5 bps) on every fill;
  prices are rounded to the tick against you, quantities rounded down. Buy fees are part of the cost
  basis. See [docs/ACCOUNTING.md](docs/ACCOUNTING.md).
* **Warm-up:** extra history before the start date is loaded so indicators are valid on day one;
  history candles are never traded. The first possible fill is the open of the first candle in range.
* **End of data:** an order with no next candle is *expired*, not filled; an open position is
  reported and valued at the last close (unrealized), not silently closed.
* **Buy-and-hold benchmark:** buys at the first in-range open with the same costs and sizing.
* **Market orders, full fills**, no partial fills, no market impact beyond slippage, no
  borrowing/shorting/leverage, no dividends (Alpaca bars are split-adjusted), no funding costs.
* **Gaps** in data are reported (dataset quality report and run warnings) and never filled.
* **Deterministic:** the same dataset fingerprint (SHA-256 of the candles), strategy version,
  parameters and costs produce identical orders, fills and metrics.
* Limits: up to `BACKTEST_MAX_CANDLES` (50,000) in-range candles, 15-year ranges, a configurable
  timeout (`BACKTEST_TIMEOUT_SECONDS`, 300 s); queued or running backtests can be cancelled.

Metrics definitions (win rate, drawdown, profit factor, Sharpe annualization and risk-free rate):
**[docs/METRICS.md](docs/METRICS.md)**.

## 18. Paper-trading limitations

* **Virtual money only.** Orders are never sent to an exchange or broker; providers are read-only.
* **Polling, not streaming:** sessions are processed every `PAPER_TICK_SECONDS` (15 s). A signal is
  decided when its candle has closed and filled at the **first fresh quote fetched after** the
  signal (ask for buys, bid for sells, plus slippage and fees), so fills can lag the candle close by
  up to one tick plus provider latency.
* **Stale data is never traded:** quotes older than `max_quote_age_seconds` (default 60 s) or older
  than the signal are ignored; the order waits and expires at the next decision point. Signals found
  late (after an outage, worker downtime or a pause) are recorded as *skipped*, not traded.
* **Market hours:** equity sessions only fill during the regular session (09:30–16:00 ET, NYSE
  holidays and early closes observed); outside it the session shows *market closed*. Crypto trades
  24/7. Coinbase publishes no candle for minutes without trades (reported as gaps).
* **Alpaca free plan:** live quotes come from IEX only (a fraction of US volume), so prices can differ
  slightly from the consolidated market.
* **Failures:** transient provider errors are retried on the next tick; authentication errors move a
  session to *error* (resume after fixing keys). Restarting workers is safe: state, pending orders and
  the last processed candle are persisted, and idempotency keys prevent duplicate orders/fills.
* **Policy:** long-only, single entry, market orders; at most 10 active sessions per user; a stopped
  session cannot be restarted (create a new one).

## 19. API documentation

With the API running:

* Swagger UI — <http://localhost:8000/api/v1/docs>
* ReDoc — <http://localhost:8000/api/v1/redoc>
* OpenAPI JSON — <http://localhost:8000/api/v1/openapi.json> (also committed as `packages/shared/openapi.json`)

Authentication is cookie-based: `POST /api/v1/auth/login` sets the HttpOnly `algolab_session` cookie
and a readable `algolab_csrf` cookie; send its value as `X-CSRF-Token` on POST/PATCH/DELETE. Errors
use `{"error": {"code", "message", "details"}, "request_id"}`; money values are decimal strings.

## 20. Security and production deployment

Implemented:

* Argon2id password hashing; login timing equalized for unknown emails.
* Opaque random session tokens in **HttpOnly, SameSite=Lax** cookies (`Secure` with `COOKIE_SECURE=true`),
  stored only as SHA-256 hashes; absolute (7 days) and idle (48 h) expiry; logout and password change
  revoke sessions.
* CSRF protection on every state-changing request (HMAC-bound token header).
* Authorization on every resource query (other users' ids return 404).
* Rate limits (Redis-backed, shared across processes): sign-in 10 per 15 min per email and 30 per IP;
  registration 20 per hour per IP.
* Strict request validation (Pydantic, `extra="forbid"`), JSON content-type enforcement, bounded
  queries and pagination, CSV imports limited to 10 MB / 200,000 rows.
* CORS restricted to `CORS_ORIGINS`; the browser uses the same-origin proxy, so the API port need not
  be public. Security headers (`nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`,
  `Permissions-Policy`); no `X-Powered-By`.
* Secrets only in environment variables; provider keys never reach the browser; no tokens in
  `localStorage`; containers run as non-root users.

Production checklist:

1. `ENVIRONMENT=production`, a random `SECRET_KEY` (≥ 32 chars), `COOKIE_SECURE=true`, explicit
   `CORS_ORIGINS` — the API refuses to start otherwise.
2. Terminate TLS at a reverse proxy/ingress in front of `web`; do **not** publish the API, Postgres or
   Redis ports (remove the `ports:` entries); set `FORWARDED_ALLOW_IPS` to the proxy addresses so
   per-IP rate limits see real client IPs.
3. Use managed or hardened Postgres/Redis with strong passwords (and Redis AUTH/TLS), and back up
   Postgres.
4. Run exactly one `scheduler`; scale `api`, `worker` and `paper-worker` horizontally as needed.
5. Collect the JSON logs (each line carries `request_id`) and alert on the health endpoints.
6. Consider adding a nonce-based Content-Security-Policy at the proxy (not included; see §21).

## 21. Known limitations

* **Alpaca was not verified against the live service** — no credentials were available while
  building. The integration follows Alpaca's documented API and is covered by mocked HTTP tests
  (requests, pagination, normalization, feeds, plan limits). Coinbase was verified live (historical
  data and a ~1.5 h live paper session with real fills).
* Paper trading polls REST quotes (default every 15 s); there is no WebSocket market-data stream.
* Strategies are long-only, single entry, market orders, one instrument per simulation; no
  shorting, leverage, stop-loss/take-profit, limit orders, partial fills or portfolio-level backtests.
* US equities: regular session only (no pre/post-market); NYSE holidays come from rules plus a small
  table of special closures that needs a yearly review (`marketdata/calendar.py`).
* DEMO DATA is synthetic and illustrates mechanics only; it says nothing about real markets.
* The Sharpe ratio uses per-candle simple returns (see METRICS.md) — comparable between runs of the
  same interval, not a substitute for a full risk model.
* No email verification, password-reset email or multi-factor authentication.
* No Content-Security-Policy header yet (other security headers are set).
* mypy strict covers the application code (`src`), not the test-suite.
* The GitHub Actions workflow was validated locally (actionlint, and every step's command run by
  hand) but has not run on GitHub yet.

## 22. Troubleshooting

| Symptom | Fix |
|---|---|
| `Cannot connect to the Docker daemon` although Docker runs | Your CLI context points elsewhere (e.g. a stopped Docker Desktop). `docker context use default` or `export DOCKER_HOST=unix:///var/run/docker.sock` |
| Port already in use | Change `WEB_HOST_PORT` / `API_HOST_PORT` / `POSTGRES_HOST_PORT` / `REDIS_HOST_PORT` in `.env` |
| Integration tests are *skipped* | Set `TEST_DATABASE_URL` (or use `make test-api`) and start `make infra` |
| `database "algolab_test" does not exist` | The init script only runs on a fresh volume: `docker compose exec postgres createdb -U algolab algolab_test` |
| `make dev-*` fails with a syntax error from `.env` | Values with spaces or parentheses must be quoted in `.env` (`.env.example` is already) |
| `VIRTUAL_ENV … does not match` warning from uv | Another virtualenv is active; run `deactivate` or call `services/api/.venv/bin/<tool>` directly |
| Backtest stays *Queued* | No worker consumes `backtests`: start `make dev-worker` (check `/api/v1/health/workers`) |
| Paper session stays *Initializing* / never ticks | The scheduler or paper worker is not running; check `docker compose ps` and `/api/v1/health/workers` |
| Session shows *stale* / *market closed* | Expected outside market hours (equities) or when the provider has no fresh quote; nothing is traded meanwhile |
| Alpaca shown as "not configured" | Set both `ALPACA_API_KEY_ID` and `ALPACA_API_SECRET_KEY`, then restart api and workers |
| `429 Too many registration/sign-in attempts` | Rate limit; wait for the window to pass (or adjust `*_RATE_LIMIT_*` in development) |
| Coinbase 429 errors | Lower `COINBASE_REQUESTS_PER_SECOND` |
| Signed out after changing `SECRET_KEY` | Expected: CSRF tokens are bound to the key; sign in again |
| `tsc` errors about `PageProps` / `LayoutProps` | Route types are generated: `npm run typecheck -w @algolab/web` runs `next typegen` first |
| Frontend shows "API unreachable" | Check `API_INTERNAL_URL` and that the API is healthy (`curl localhost:8000/api/v1/health/ready`) |

---

## Requirements status

Status of the acceptance criteria, as verified on 2026-10-18 (commands and results in
[IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)).

| Criterion | Status | Evidence |
|---|---|---|
| Frontend, backend, migrations, workers start | ✅ | `docker compose up -d --build --wait`: all services healthy, `migrate` exits 0 |
| User authentication | ✅ | API integration tests; Playwright `auth.spec.ts` |
| Dashboard shows persisted data | ✅ | Dashboard API test; E2E demo flow |
| Three strategies compute genuine indicators and valid signals | ✅ | Indicator tests vs. independent pandas references; signal tests; E2E per strategy |
| Historical data loading (providers, demo, CSV) | ✅ | Provider/validation/CSV tests; live Coinbase fetch verified; Alpaca mocked only (§21) |
| Historical simulation runs real strategy logic; orders/fills persisted | ✅ | Engine + backtest API tests; E2E |
| Balances, fees, slippage, P&L, win rate, drawdown correct | ✅ | Accounting identity asserted after every fill; hand-computed engine and metrics tests |
| No-lookahead | ✅ | Strategy tests (future candles don't change past signals) and engine tests (next-open execution, no fill without a next candle) |
| Candlestick chart, fill markers, equity curves | ✅ | Results component tests; E2E checks marker count = fills = exported rows |
| Buy-and-hold comparison | ✅ | Engine tests; results page |
| Saved backtests survive refresh | ✅ | E2E demo flow (reload + reopen, same P&L and markers) |
| Paper-trading controls; never real money | ✅ | Lifecycle, idempotency, concurrency, stale-data, market-closure tests; E2E create/start/pause/resume/stop; no order-routing code exists |
| Trade history searchable and persisted; exports | ✅ | Trades API tests; export tests; E2E CSV download |
| Responsive frontend | ✅ | Mobile layouts checked in a browser at phone width |
| Validated forms and API inputs | ✅ | Zod schemas built from API parameter specs; Pydantic `extra="forbid"`; tests for both |
| Automated tests pass; production build succeeds | ✅ | See IMPLEMENTATION_PLAN.md → Verified commands |
| Docker Compose functional | ✅ | Playwright suite passes against the Compose stack |
| `.env.example` complete; no hardcoded credentials | ✅ | Every setting documented; only development placeholders |
| Alpaca live verification | ⚠️ | Not possible without credentials (documented in §21) |
