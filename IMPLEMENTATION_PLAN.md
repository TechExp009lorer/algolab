# AlgoLab — Implementation Plan & Continuity Log

> Living document. If a session runs out of context, resume from "Current status" and
> "Remaining work". Architecture details: `docs/ARCHITECTURE.md`.

## 1. Environment assessment (2026-10-17)

| Item | Finding | Decision |
|---|---|---|
| Workspace | Empty directory | Monorepo created from scratch (`git init`, no commits made by the agent) |
| Python | System 3.9 / 3.10 only | Current FastAPI, SQLAlchemy 2.1, pandas 3, NumPy 2.5 need ≥3.11/3.12 → **Python 3.13 via `uv`** (installed to `~/.local/bin/uv`) |
| Node | v22.16.0, npm 10.9 | Next.js 16.4 (needs ≥20.9), Vitest 5 (needs ≥22.12) |
| TypeScript | npm `latest` = 7.0 (native port) | **TypeScript 5.9** — `typescript-eslint` peer range is `<6.1`; `create-next-app@16.4.2` pins `^5` |
| ESLint | npm `latest` = 10 | **ESLint 9** (pinned by `create-next-app` / `eslint-config-next` 16.4) |
| Docker | CLI default context points to a stopped Docker Desktop; system daemon works | Use `DOCKER_HOST=unix:///var/run/docker.sock` on this machine (README → Troubleshooting) |
| Ports in use | 3000, 5432, 5433, 6379, 6380, 8080–8098, 9000 … (another project's `stretus-*` containers) | AlgoLab uses **web 3100, API 8000, Postgres 5544, Redis 6390**; other containers never touched |
| Network | Coinbase public API reachable; Alpaca returns 401 without keys | Coinbase verified live (historical, quotes, live paper session, opt-in network test); Alpaca implemented against official docs, unverified without keys |

## 2. Architecture decisions (summary)

* **Modular monolith**: one Python package `algolab` (in `services/api`) = domain + FastAPI app + Celery
  tasks; the same image runs as `api`, `worker`, `paper-worker`, `scheduler`, `migrate`
  (`services/worker/entrypoint.sh`).
* **Pure engine** (no I/O): strategies, execution, accounting, metrics are deterministic and unit tested.
* **One strategy implementation** (incremental) for backtests, live sessions and chart overlays.
* **Decimal money**, float indicators; DB `NUMERIC(30,10)`.
* **Execution**: backtest → next candle open; live → first fresh quote after the signal. Stale signals
  (catch-up after outages/pauses) are skipped, stale quotes never used.
* **Accounting**: average cost, buy fees capitalized; `equity − start == realized + unrealized` tested.
* **Policy**: long-only, single entry, no leverage/shorting; redundant signals logged as ignored.
* **Virtual portfolio**: main account (default $100k) funds paper sessions; released on stop.
* **Market data**: providers (coinbase, alpaca, demo, csv, simulated) + Postgres cache with coverage
  tracking; validation reports gaps, never fills them.
* **Security**: Argon2id, opaque server sessions (hashed), HttpOnly SameSite=Lax cookies, CSRF header
  bound to the session via HMAC, Redis rate limits, per-user ownership checks on every query.
* **Frontend**: Next.js 16 App Router (Cache Components + Partial Prefetching), same-origin proxy route
  to the API, TanStack Query, RHF + Zod, shadcn/ui (Radix), lightweight-charts v5, Recharts 3.
* **Scheduler liveness**: celery beat runs `HeartbeatScheduler` (touches a file every loop, ≤ 30 s);
  `python -m algolab.cli scheduler-health` is the container healthcheck, so `docker compose up --wait`
  covers every service.

## 3. Phases

- [x] Phase 1 — Assessment, plan, skeleton
- [x] Phase 2 — Backend foundation (config, DB models, migrations, auth, health, tests)
- [x] Phase 3 — Market data + strategies + engine + accounting + metrics (+ tests)
- [x] Phase 4 — Celery/Redis, background backtests, live paper trading (+ tests)
- [x] Phase 5 — Frontend application (all pages)
- [x] Phase 6 — Integration (charts, markers, exports, comparison, SSE)
- [x] Phase 7 — Testing & debugging (pytest, vitest, lint, typecheck, build, Playwright)
- [x] Phase 8 — Deployment readiness (Dockerfiles, compose healthchecks, Makefile, CI workflow, `.env.example`, README + docs)
- [x] Phase 9 — Final audit against requirements (README → "Requirements status")

## 4. Current status (2026-10-18)

Feature-complete and verified locally (§5). The Docker Compose stack (built from the final code) is
running on this machine. Nothing is committed to git yet.

Changes in the final session (Phase 8/9):

* `Makefile` (setup, infra, migrate, dev-*, up/down/logs, test-*, lint, api-types, demo-data).
* `.github/workflows/ci.yml`: backend (ruff, mypy, migrations upgrade/check/downgrade/upgrade, seed ×2,
  pytest with coverage ≥ 85 %), frontend (eslint, typecheck, vitest, build), API-type drift check,
  e2e (compose `--wait` + Playwright, artifacts on failure). Action versions checked against GitHub
  releases (checkout v7, setup-node v7, setup-uv v10, upload-artifact v7); validated with actionlint.
* Scheduler heartbeat + healthcheck (was the only service without one; `up --wait` failed on it).
* Web `typecheck` script runs `next typegen` first (a clean checkout failed `tsc` on route types).
* Regenerated `packages/shared` (drift: paper trades `sort`/`order` params).
* Removed every avoidable lint/type suppression: Decimal exponent check, annotated-types bounds,
  test ignores, two `react-hooks/exhaustive-deps` disables (memoized lookup; `useEffectEvent` for chart
  creation). Remaining `noqa` are justified one-liners (side-effect imports, jitter RNG, dev secret).
* Removed dead settings (`app_name`, `max_virtual_balance`); `.env.example` value quoting fixed (bash
  could not source it); `formatPrice(0)` now renders `$0.00` on chart axes.
* Opt-in live provider tests (`make test-network`; Coinbase passes against the real API).
* README (22 sections + requirements status), `docs/ARCHITECTURE.md`, `STRATEGIES.md`,
  `ACCOUNTING.md`, `METRICS.md`, `services/api/README.md`, `services/worker/README.md`.

## 5. Verified commands (final run, 2026-10-18)

| Command | Result |
|---|---|
| `cd services/api && uv sync` | Python 3.13.16 venv, pinned via `uv.lock` |
| `docker compose up -d postgres redis` | Postgres 17 (:5544), Redis 7 (:6390) healthy |
| `ruff check src tests` · `ruff format --check src tests` · `mypy src` (strict) | clean (83 source files) |
| `alembic check` (dev DB) | no drift |
| CI migration sequence on a scratch DB (upgrade → check → downgrade base → upgrade → seed ×2) | passes; seed idempotent; scratch DB dropped afterwards |
| `make test-api` | **185 passed, 2 skipped** (opt-in network tests), **91 %** line coverage |
| `make test-network` | Coinbase live check passed; Alpaca skipped (no keys) |
| `npm run lint / typecheck / test / build -w @algolab/web` | eslint 0 findings · tsc clean · **31** vitest tests · production build OK |
| `npm run generate:api-types` | in sync after regeneration |
| `actionlint .github/workflows/ci.yml` | no findings |
| `docker compose build && docker compose up -d --wait` | exit 0; all 7 long-running services healthy; `migrate` exits 0 |
| `npm run test:e2e` against the Compose stack | **9 passed** (incl. the mandatory demo scenario, RSI/MACD, paper lifecycle, auth) |
| Browser check: theme toggle re-creates the chart | no console errors; screenshots reviewed |
| Live Coinbase paper session (BTC-USD 1m, SMA 3/8, ~1.5 h, earlier session) | 14 real-data fills at fresh quotes after signals; capital released on stop |

## 6. Remaining work / known gaps

* Alpaca integration is untested against the live service (no credentials available here); unit
  tests cover request building, pagination, normalization, feed labelling and entitlements; run
  `make test-network` with keys in `.env` to verify.
* The CI workflow has not run on GitHub yet (no remote); each step was run locally.
* Paper fills use the provider's REST quote at tick time (polling, default 15 s), not a WebSocket
  stream; latency is documented.
* Single-instrument, long-only, single-entry policy (no shorting, pyramiding, stops, limit orders).
* NYSE holiday calendar is rule-based with a small table of special closures (update yearly).
* No Content-Security-Policy header (needs nonces with Next.js inline scripts); no email
  verification / password reset by email / MFA.
* mypy strict covers `src` only (the test-suite would need ~120 annotations).
