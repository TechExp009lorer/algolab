# algolab (backend package)

Python 3.13 package with the AlgoLab domain model, trading engine, FastAPI app and Celery tasks.
Setup, configuration and operations: see the [repository README](../../README.md) and
[docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md).

```bash
uv sync                                    # create .venv from uv.lock
.venv/bin/uvicorn algolab.api.app:app --reload --port 8000
.venv/bin/celery -A algolab.worker.celery_app worker -Q backtests,paper,marketdata,default
.venv/bin/celery -A algolab.worker.celery_app beat
.venv/bin/alembic upgrade head && .venv/bin/python -m algolab.cli seed
TEST_DATABASE_URL=postgresql+psycopg://algolab:algolab@localhost:5544/algolab_test .venv/bin/pytest tests
.venv/bin/ruff check src tests && .venv/bin/mypy src
```

`python -m algolab.cli --help` lists the operational commands (`seed`, `generate-demo-data`,
`scheduler-health`).
