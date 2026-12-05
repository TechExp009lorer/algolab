"""Provider health checks, cached in Redis (shared by API and workers) with an in-process fallback."""

from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime
from typing import cast

import redis

from algolab.config import get_settings
from algolab.marketdata.base import ProviderStatus
from algolab.marketdata.registry import get_registry

logger = logging.getLogger(__name__)
CACHE_TTL_SECONDS = 90
_KEY = "algolab:provider_status:{}"
_local: dict[str, tuple[float, ProviderStatus]] = {}
_lock = threading.Lock()


def _redis() -> redis.Redis:
    return redis.Redis.from_url(get_settings().redis_url, socket_connect_timeout=1.0, socket_timeout=1.0)


def _serialize(status: ProviderStatus) -> str:
    return json.dumps(
        {
            "source": status.source,
            "state": status.state,
            "message": status.message,
            "checked_at": status.checked_at.isoformat(),
            "latency_ms": status.latency_ms,
        }
    )


def _deserialize(raw: str | bytes) -> ProviderStatus:
    data = json.loads(raw)
    return ProviderStatus(
        data["source"], data["state"], data["message"], datetime.fromisoformat(data["checked_at"]), data["latency_ms"]
    )


def refresh_all_statuses() -> list[ProviderStatus]:
    statuses = []
    for provider in get_registry().all():
        status = provider.check_status()
        statuses.append(status)
        _store(status)
    return statuses


def _store(status: ProviderStatus) -> None:
    with _lock:
        _local[status.source] = (time.monotonic(), status)
    try:
        _redis().set(_KEY.format(status.source), _serialize(status), ex=CACHE_TTL_SECONDS)
    except redis.RedisError:
        logger.debug("provider status cache unavailable")


def get_status(source_id: str, *, refresh_if_missing: bool = True) -> ProviderStatus | None:
    try:
        raw = cast(bytes | None, _redis().get(_KEY.format(source_id)))
        if raw:
            return _deserialize(raw)
    except redis.RedisError:
        pass
    with _lock:
        cached = _local.get(source_id)
    if cached and time.monotonic() - cached[0] < CACHE_TTL_SECONDS:
        return cached[1]
    if not refresh_if_missing:
        return None
    try:
        provider = get_registry().get(source_id)
    except Exception:
        return None
    status = provider.check_status()
    _store(status)
    return status
