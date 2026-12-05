"""Authentication: Argon2id password hashing and server-side sessions.

* The session cookie holds a random 256-bit token; only its SHA-256 hash is stored, so a database
  leak does not reveal usable session tokens.
* Sessions expire absolutely (``SESSION_TTL_HOURS``) and after inactivity (``SESSION_IDLE_TIMEOUT_HOURS``).
* CSRF: the API requires an ``X-CSRF-Token`` header on state-changing requests whose value equals
  ``HMAC-SHA256(SECRET_KEY, "csrf:" + session_token_hash)``. The value is delivered in a readable
  (non-HttpOnly) cookie so the same-origin frontend can echo it; other origins cannot read it.
"""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from algolab.config import Settings
from algolab.domain.intervals import utcnow
from algolab.models import User, UserSession, UserSettings
from algolab.services import accounts
from algolab.services.errors import AuthenticationError, ConflictError, ValidationFailedError

password_hasher = PasswordHasher()  # argon2id with library-recommended parameters
_DUMMY_HASH = password_hasher.hash("timing-equalizer-not-a-real-password")
LAST_SEEN_UPDATE_INTERVAL = timedelta(minutes=5)
MAX_TOKEN_LENGTH = 128


def _validate_password_strength(password: str) -> str:
    if len(password) < 10:
        raise ValueError("password must be at least 10 characters")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValueError("password must contain at least one letter and one number")
    if password.strip() != password:
        raise ValueError("password must not start or end with whitespace")
    return password


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=320)
    password: str = Field(min_length=10, max_length=128)
    display_name: str = Field(min_length=1, max_length=80)

    @field_validator("password")
    @classmethod
    def _strong(cls, value: str) -> str:
        return _validate_password_strength(value)

    @field_validator("display_name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("display name is required")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=320)
    password: str = Field(min_length=1, max_length=128)


class PasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _strong(cls, value: str) -> str:
        return _validate_password_strength(value)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def csrf_token_for(token_hash: str, settings: Settings) -> str:
    key = settings.secret_key.get_secret_value().encode()
    return hmac.new(key, f"csrf:{token_hash}".encode(), hashlib.sha256).hexdigest()


def register_user(db: Session, req: RegisterRequest, settings: Settings) -> User:
    email = str(req.email).strip().lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise ConflictError("An account with this email address already exists")
    if req.password.lower() == email:
        raise ValidationFailedError("Password must not be the same as the email address")
    user = User(email=email, password_hash=password_hasher.hash(req.password), display_name=req.display_name)
    user.settings = UserSettings()
    db.add(user)
    db.flush()
    accounts.create_main_account(db, user, settings.default_virtual_balance)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        with contextlib.suppress(VerificationError):  # equalize timing: don't reveal whether the email exists
            password_hasher.verify(_DUMMY_HASH, password)
        raise AuthenticationError("Invalid email or password")
    try:
        password_hasher.verify(user.password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError) as exc:
        raise AuthenticationError("Invalid email or password") from exc
    if not user.is_active:
        raise AuthenticationError("This account is disabled")
    if password_hasher.check_needs_rehash(user.password_hash):
        user.password_hash = password_hasher.hash(password)
    user.last_login_at = utcnow()
    return user


def create_session(
    db: Session, user: User, settings: Settings, ip: str | None = None, user_agent: str | None = None
) -> tuple[str, UserSession]:
    token = secrets.token_urlsafe(32)
    now = utcnow()
    session = UserSession(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=now + timedelta(hours=settings.session_ttl_hours),
        last_seen_at=now,
        ip_address=(ip or "")[:64] or None,
        user_agent=(user_agent or "")[:400] or None,
    )
    db.add(session)
    db.flush()
    return token, session


def resolve_session(db: Session, token: str | None, settings: Settings) -> UserSession | None:
    if not token or len(token) > MAX_TOKEN_LENGTH:
        return None
    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(token), UserSession.revoked_at.is_(None))
    )
    if session is None:
        return None
    now = utcnow()
    if session.expires_at <= now or session.last_seen_at + timedelta(hours=settings.session_idle_timeout_hours) <= now:
        return None
    if now - session.last_seen_at > LAST_SEEN_UPDATE_INTERVAL:
        session.last_seen_at = now
    return session


def revoke_session(db: Session, session: UserSession) -> None:
    session.revoked_at = utcnow()


def rotate_session(
    db: Session, session: UserSession, settings: Settings, ip: str | None, user_agent: str | None
) -> tuple[str, UserSession]:
    revoke_session(db, session)
    return create_session(db, session.user, settings, ip, user_agent)


def change_password(db: Session, user: User, req: PasswordChangeRequest, current_session: UserSession) -> None:
    try:
        password_hasher.verify(user.password_hash, req.current_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError) as exc:
        raise ValidationFailedError("Current password is incorrect") from exc
    user.password_hash = password_hasher.hash(req.new_password)
    # revoke every other session of this user
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.id != current_session.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
