from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from algolab.api.deps import Auth, DbSession, RateLimiterDep, SettingsDep, client_ip
from algolab.api.schemas.auth import MeOut, UserOut, UserSettingsOut
from algolab.api.schemas.common import ERROR_RESPONSES
from algolab.config import Settings
from algolab.models import User, UserSession
from algolab.services import auth as auth_service
from algolab.services.errors import RateLimitError

router = APIRouter(prefix="/auth", tags=["auth"], responses=ERROR_RESPONSES)


def set_session_cookies(response: Response, token: str, session: UserSession, settings: Settings) -> str:
    max_age = settings.session_ttl_hours * 3600
    csrf = auth_service.csrf_token_for(session.token_hash, settings)
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
    response.set_cookie(
        settings.csrf_cookie_name,
        csrf,
        max_age=max_age,
        httponly=False,  # readable by the same-origin frontend, which echoes it in X-CSRF-Token
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
    return csrf


def clear_session_cookies(response: Response, settings: Settings) -> None:
    for name in (settings.session_cookie_name, settings.csrf_cookie_name):
        response.delete_cookie(name, path="/", secure=settings.cookie_secure, samesite=settings.cookie_samesite)


def me_out(user: User, session: UserSession, settings: Settings) -> MeOut:
    return MeOut(
        user=UserOut.model_validate(user),
        settings=UserSettingsOut.model_validate(user.settings),
        csrf_token=auth_service.csrf_token_for(session.token_hash, settings),
        session_expires_at=session.expires_at,
    )


def _limit(limiter: RateLimiterDep, key: str, limit: int, window: int, what: str) -> None:
    allowed, retry_after = limiter.hit(key, limit, window)
    if not allowed:
        raise RateLimitError(f"Too many {what} attempts. Try again in {retry_after} seconds.", retry_after=retry_after)


@router.post("/register", response_model=MeOut, status_code=status.HTTP_201_CREATED, summary="Create an account")
def register(
    req: auth_service.RegisterRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: SettingsDep,
    limiter: RateLimiterDep,
) -> MeOut:
    ip = client_ip(request)
    _limit(
        limiter,
        f"register:ip:{ip}",
        settings.register_rate_limit_attempts,
        settings.register_rate_limit_window_seconds,
        "registration",
    )
    user = auth_service.register_user(db, req, settings)
    token, session = auth_service.create_session(db, user, settings, ip, request.headers.get("user-agent"))
    set_session_cookies(response, token, session, settings)
    db.refresh(user)
    return me_out(user, session, settings)


@router.post("/login", response_model=MeOut, summary="Sign in (sets HttpOnly session cookie)")
def login(
    req: auth_service.LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: SettingsDep,
    limiter: RateLimiterDep,
) -> MeOut:
    ip = client_ip(request)
    email = str(req.email).lower()
    window = settings.login_rate_limit_window_seconds
    _limit(limiter, f"login:ip:{ip}", settings.login_rate_limit_attempts * 3, window, "sign-in")
    _limit(limiter, f"login:email:{email}", settings.login_rate_limit_attempts, window, "sign-in")
    user = auth_service.authenticate(db, email, req.password)
    token, session = auth_service.create_session(db, user, settings, ip, request.headers.get("user-agent"))
    set_session_cookies(response, token, session, settings)
    return me_out(user, session, settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Sign out (revokes the session)")
def logout(ctx: Auth, response: Response, db: DbSession, settings: SettingsDep) -> Response:
    auth_service.revoke_session(db, ctx.session)
    clear_session_cookies(response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=MeOut, summary="Current user")
def me(ctx: Auth, settings: SettingsDep) -> MeOut:
    return me_out(ctx.user, ctx.session, settings)


@router.post("/refresh", response_model=MeOut, summary="Rotate the session token and extend its lifetime")
def refresh(ctx: Auth, request: Request, response: Response, db: DbSession, settings: SettingsDep) -> MeOut:
    token, session = auth_service.rotate_session(
        db, ctx.session, settings, client_ip(request), request.headers.get("user-agent")
    )
    set_session_cookies(response, token, session, settings)
    return me_out(ctx.user, session, settings)
