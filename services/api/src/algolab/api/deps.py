"""FastAPI dependencies: database session, authentication, CSRF and shared services."""

from __future__ import annotations

import hmac
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

import redis
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from algolab.config import Settings, get_settings
from algolab.db.session import get_session_factory
from algolab.marketdata.registry import ProviderRegistry, get_registry
from algolab.models import User, UserSession
from algolab.services import auth as auth_service
from algolab.services.errors import AuthenticationError, PermissionDeniedError
from algolab.services.ratelimit import FailOpenRateLimiter, MemoryRateLimiter, RateLimiter, RedisRateLimiter

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def get_db() -> Iterator[Session]:
    """Request-scoped session; commits *before* the response is sent (see ``scope="function"``)."""
    db = get_session_factory()()
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db, scope="function")]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def provider_registry() -> ProviderRegistry:
    return get_registry()


RegistryDep = Annotated[ProviderRegistry, Depends(provider_registry)]


@lru_cache(maxsize=1)
def _redis_client(url: str) -> redis.Redis:
    return redis.Redis.from_url(url, socket_connect_timeout=1.0, socket_timeout=2.0)


def get_redis(settings: SettingsDep) -> redis.Redis:
    return _redis_client(settings.redis_url)


_memory_limiter = MemoryRateLimiter()


def get_rate_limiter(settings: SettingsDep) -> RateLimiter:
    if settings.rate_limit_backend == "memory":
        return _memory_limiter
    return FailOpenRateLimiter(RedisRateLimiter(_redis_client(settings.redis_url)), _memory_limiter)


RateLimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]


@dataclass(frozen=True, slots=True)
class AuthContext:
    user: User
    session: UserSession


def client_ip(request: Request) -> str:
    # uvicorn's ProxyHeadersMiddleware (trusted FORWARDED_ALLOW_IPS) already rewrote request.client
    return request.client.host if request.client else "unknown"


def get_auth(request: Request, db: DbSession, settings: SettingsDep) -> AuthContext:
    token = request.cookies.get(settings.session_cookie_name)
    session = auth_service.resolve_session(db, token, settings)
    if session is None or not session.user.is_active:
        if token:  # stale/revoked cookie: tell the client to drop it
            raise AuthenticationError("Your session has expired. Please sign in again.", clear_session=True)
        raise AuthenticationError("Authentication required")
    if request.method in UNSAFE_METHODS:
        expected = auth_service.csrf_token_for(session.token_hash, settings)
        provided = request.headers.get(settings.csrf_header_name, "")
        if not provided or not hmac.compare_digest(provided, expected):
            raise PermissionDeniedError("Missing or invalid CSRF token")
    return AuthContext(user=session.user, session=session)


Auth = Annotated[AuthContext, Depends(get_auth)]


def current_user(ctx: Auth) -> User:
    return ctx.user


CurrentUser = Annotated[User, Depends(current_user)]
