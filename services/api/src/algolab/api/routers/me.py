from __future__ import annotations

from fastapi import APIRouter, status
from fastapi.responses import Response
from sqlalchemy import func, select

from algolab.api.deps import Auth, CurrentUser, DbSession
from algolab.api.schemas.auth import ProfileUpdate, SettingsUpdate, UserOut, UserSettingsOut, VirtualAccountReset
from algolab.api.schemas.common import ERROR_RESPONSES
from algolab.domain.enums import CashTransactionType
from algolab.domain.intervals import utcnow
from algolab.models import PaperTradingSession
from algolab.services import accounts
from algolab.services import auth as auth_service
from algolab.services.errors import ConflictError

router = APIRouter(prefix="/me", tags=["account"], responses=ERROR_RESPONSES)


@router.get("/settings", response_model=UserSettingsOut, summary="User settings and simulation defaults")
def get_settings_(user: CurrentUser) -> UserSettingsOut:
    return UserSettingsOut.model_validate(user.settings)


@router.patch("/settings", response_model=UserSettingsOut, summary="Update settings / defaults")
def update_settings(req: SettingsUpdate, user: CurrentUser, db: DbSession) -> UserSettingsOut:
    for field, value in req.model_dump(exclude_none=True).items():
        setattr(user.settings, field, value)
    db.flush()
    return UserSettingsOut.model_validate(user.settings)


@router.patch("/profile", response_model=UserOut, summary="Update profile")
def update_profile(req: ProfileUpdate, user: CurrentUser, db: DbSession) -> UserOut:
    user.display_name = req.display_name.strip()
    db.flush()
    return UserOut.model_validate(user)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT, summary="Change password (signs out other sessions)")
def change_password(req: auth_service.PasswordChangeRequest, ctx: Auth, db: DbSession) -> Response:
    auth_service.change_password(db, ctx.user, req, ctx.session)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/virtual-account/reset", summary="Reset the main virtual account balance")
def reset_virtual_account(req: VirtualAccountReset, user: CurrentUser, db: DbSession) -> dict[str, str]:
    """Allowed only when no paper-trading session holds reserved capital (all stopped and released)."""
    holding = db.scalar(
        select(func.count())
        .select_from(PaperTradingSession)
        .where(PaperTradingSession.user_id == user.id, PaperTradingSession.capital_released_at.is_(None))
    )
    if holding:
        raise ConflictError(
            f"{holding} paper-trading session(s) still hold virtual capital. Stop them (and let any open position "
            "be liquidated) before resetting the account."
        )
    main = accounts.get_main_account(db, user.id, lock=True)
    now = utcnow()
    delta = req.initial_balance - main.cash_balance
    accounts.post_cash(
        db,
        main,
        ts=now,
        type=CashTransactionType.RESET_ADJUSTMENT,
        amount=delta,
        description=f"Virtual account reset to {req.initial_balance:,.2f}",
    )
    main.starting_balance = req.initial_balance
    main.epoch_started_at = now
    db.flush()
    return {"cash_balance": format(main.cash_balance, "f"), "epoch_started_at": now.isoformat()}
