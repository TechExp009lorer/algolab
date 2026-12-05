#!/bin/sh
# AlgoLab backend process roles (all share the `algolab` Python package):
#
#   api           FastAPI HTTP API (uvicorn)
#   worker        Celery worker for historical backtests + housekeeping   (queues: backtests, default)
#   paper-worker  Celery worker for live paper trading + market data      (queues: paper, marketdata)
#   scheduler     Celery beat: schedules paper ticks, provider checks, snapshots (never executes work)
#   migrate       Apply Alembic migrations and seed reference/demo data (idempotent), then exit
#
# Usage: algolab-entrypoint <role> [extra args]
set -eu

role="${1:-api}"
[ "$#" -gt 0 ] && shift
log_level="$(echo "${LOG_LEVEL:-INFO}" | tr '[:upper:]' '[:lower:]')"

case "$role" in
  api)
    exec uvicorn algolab.api.app:app \
      --host 0.0.0.0 --port "${PORT:-8000}" \
      --workers "${API_WORKERS:-2}" \
      --proxy-headers \
      --log-level "$log_level" "$@"
    ;;
  worker)
    exec celery -A algolab.worker.celery_app worker \
      -Q backtests,default -n "backtests@%h" \
      --concurrency "${WORKER_CONCURRENCY:-2}" --loglevel "$log_level" "$@"
    ;;
  paper-worker)
    exec celery -A algolab.worker.celery_app worker \
      -Q paper,marketdata -n "paper@%h" \
      --concurrency "${PAPER_WORKER_CONCURRENCY:-2}" --loglevel "$log_level" "$@"
    ;;
  scheduler)
    exec celery -A algolab.worker.celery_app beat \
      --schedule "${BEAT_SCHEDULE_FILE:-/tmp/celerybeat-schedule}" --loglevel "$log_level" "$@"
    ;;
  migrate)
    alembic upgrade head
    exec python -m algolab.cli seed "$@"
    ;;
  *)
    exec "$role" "$@"
    ;;
esac
