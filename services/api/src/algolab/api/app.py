"""FastAPI application factory. Run with ``uvicorn algolab.api.app:app``."""

from __future__ import annotations

import logging
import re
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from algolab import DISCLAIMER, __version__
from algolab.api.errors import install_error_handlers
from algolab.api.routers import auth, backtests, health, market, me, paper, portfolio, strategies
from algolab.config import get_settings
from algolab.logging_config import configure_logging, request_id_var

logger = logging.getLogger("algolab.api")
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
QUIET_PATHS = ("/health/", "/stream")


class RequestContextMiddleware:
    """Request id propagation, access logging and security headers (pure ASGI: safe for streaming)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = ""
        for key, value in scope.get("headers", []):
            if key == b"x-request-id":
                incoming = value.decode("latin-1")
                break
        request_id = incoming if _REQUEST_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("X-Frame-Options", "DENY")
                headers.setdefault("Referrer-Policy", "same-origin")
                if "cache-control" not in headers:
                    headers["Cache-Control"] = "no-store"
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            path = scope.get("path", "")
            level = logging.DEBUG if any(p in path for p in QUIET_PATHS) else logging.INFO
            logger.log(
                level,
                "request",
                extra={
                    "method": scope.get("method"),
                    "path": path,
                    "status": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )
            request_id_var.reset(token)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    logger.info(
        "AlgoLab API starting",
        extra={
            "environment": settings.environment,
            "version": __version__,
            "backtests": settings.task_execution_mode,
        },
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    prefix = settings.api_prefix
    app = FastAPI(
        title="AlgoLab API",
        version=__version__,
        description=(
            "Backend for **AlgoLab**, an educational algorithmic trading simulator.\n\n"
            f"> {DISCLAIMER}\n\n"
            "Authentication uses an HttpOnly session cookie. State-changing requests must also send the "
            "`X-CSRF-Token` header with the value of the `algolab_csrf` cookie. Monetary values are exact "
            "decimal strings; chart series use floats and UTC Unix timestamps (seconds)."
        ),
        docs_url=f"{prefix}/docs",
        redoc_url=f"{prefix}/redoc",
        openapi_url=f"{prefix}/openapi.json",
        lifespan=lifespan,
    )
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", settings.csrf_header_name, "X-Request-ID"],
        expose_headers=["X-Request-ID", "Content-Disposition"],
    )
    install_error_handlers(app)
    for module in (health, auth, me, market, strategies, backtests, paper, portfolio):
        app.include_router(module.router, prefix=prefix)
    return app


app = create_app()
