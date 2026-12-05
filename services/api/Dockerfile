# syntax=docker/dockerfile:1.7
# AlgoLab backend image: FastAPI API, Celery workers, Celery beat and migrations share this image
# (one Python package, different entrypoints — see services/worker/entrypoint.sh).
# Build context: ./services   (docker build -f services/api/Dockerfile services)

FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

FROM base AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
# dependencies first (cached layer), then the project itself
COPY api/pyproject.toml api/uv.lock api/README.md api/.python-version ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
COPY api/src ./src
COPY api/alembic.ini ./alembic.ini
COPY api/migrations ./migrations
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

FROM base AS runtime
RUN groupadd --system --gid 10001 algolab \
    && useradd --system --uid 10001 --gid algolab --home-dir /app --shell /usr/sbin/nologin algolab
COPY --from=builder --chown=algolab:algolab /app /app
COPY --chown=algolab:algolab worker/entrypoint.sh /usr/local/bin/algolab-entrypoint
RUN chmod 0755 /usr/local/bin/algolab-entrypoint
ENV PATH="/app/.venv/bin:${PATH}" \
    ENVIRONMENT=production \
    LOG_JSON=true
USER algolab
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/live', timeout=3)" || exit 1
ENTRYPOINT ["algolab-entrypoint"]
CMD ["api"]
