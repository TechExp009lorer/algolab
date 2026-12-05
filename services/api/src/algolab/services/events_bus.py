"""Best-effort fan-out of live updates through Redis pub/sub (consumed by the SSE endpoint).

Publishing never affects correctness: the database is the source of truth and the frontend also
polls, so a lost message only delays a UI refresh.
"""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from typing import Any

import redis

from algolab.config import get_settings

logger = logging.getLogger(__name__)


def session_channel(session_id: object) -> str:
    return f"algolab:paper:{session_id}"


@lru_cache(maxsize=1)
def _client(url: str) -> redis.Redis:
    return redis.Redis.from_url(url, socket_connect_timeout=1.0, socket_timeout=1.0)


def publish(channel: str, payload: dict[str, Any]) -> None:
    try:
        _client(get_settings().redis_url).publish(channel, json.dumps(payload, default=str))
    except redis.RedisError:
        logger.debug("live update not published (Redis unavailable)", extra={"channel": channel})
