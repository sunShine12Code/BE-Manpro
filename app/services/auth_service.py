from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.security import create_access_token, verify_password
from app.models.audit_model import AuditLog
from app.models.user_model import User
from app.schemas.auth_schema import AuthUserSummary, LoginResponse


async def authenticate_user(
    db: AsyncSession, username: str, password: str
) -> LoginResponse:
    """Authenticate user, enforce brute-force lockout (SB-01), and issue JWT."""
    clean_username = username.strip()
    result = await db.execute(select(User).where(User.username == clean_username))
    user = result.scalar_one_or_none()

    if user is None:
        raise UnauthorizedException("Invalid username or password")

    if not user.is_active:
        raise ForbiddenException("Account is inactive")

    now = datetime.now(timezone.utc)
    locked_until = (
        user.locked_until.replace(tzinfo=timezone.utc)
        if user.locked_until is not None and user.locked_until.tzinfo is None
        else user.locked_until
    )
    if locked_until is not None and locked_until > now:
        raise ForbiddenException(
            "Account is temporarily locked due to too many failed login attempts",
            code="ACCOUNT_LOCKED",
        )

    if not verify_password(password, user.hashed_password):
        user.failed_login_attempts += 1
        db.add(
            AuditLog(
                user_id=user.id,
                username_snapshot=user.username,
                action="LOGIN_FAILED",
                entity_type="user",
                entity_id=user.id,
                details={"failed_login_attempts": user.failed_login_attempts},
            )
        )

        if user.failed_login_attempts >= settings.MAX_LOGIN_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
            db.add(
                AuditLog(
                    user_id=user.id,
                    username_snapshot=user.username,
                    action="ACCOUNT_LOCKED",
                    entity_type="user",
                    entity_id=user.id,
                    details={
                        "failed_login_attempts": user.failed_login_attempts,
                        "locked_until": user.locked_until.isoformat(),
                    },
                )
            )
            await db.commit()
            raise ForbiddenException(
                "Account is temporarily locked due to too many failed login attempts",
                code="ACCOUNT_LOCKED",
            )

        await db.commit()
        raise UnauthorizedException("Invalid username or password")

    user.failed_login_attempts = 0
    user.locked_until = None
    await db.commit()
    await db.refresh(user)

    access_token = create_access_token(user_id=user.id, role=user.role)
    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        user=AuthUserSummary.model_validate(user),
    )
