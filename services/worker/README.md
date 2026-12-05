# Process roles

The backend image (`services/api/Dockerfile`) contains one Python package and runs in several roles,
selected by the first argument of `entrypoint.sh` (installed as `algolab-entrypoint`):

| Role | Command | Queues / purpose |
|---|---|---|
| `api` | uvicorn `algolab.api.app:app` (`API_WORKERS` processes, proxy headers) | HTTP API |
| `worker` | `celery worker -Q backtests,default` | historical backtests, housekeeping |
| `paper-worker` | `celery worker -Q paper,marketdata` | live paper-trading ticks, provider health |
| `scheduler` | `celery beat` (`HeartbeatScheduler`) | schedules periodic work only; run exactly one |
| `migrate` | `alembic upgrade head` + `python -m algolab.cli seed` | one-shot, idempotent |

Any other argument is executed as a command (e.g. `algolab-entrypoint python -m algolab.cli --help`).
Concurrency: `WORKER_CONCURRENCY`, `PAPER_WORKER_CONCURRENCY`; log level: `LOG_LEVEL`.
See [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md) for the queue layout and periodic jobs.
