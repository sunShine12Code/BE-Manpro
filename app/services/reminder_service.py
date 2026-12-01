from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.reminder_model import ReminderSetting
from app.models.user_model import User
from app.schemas.reminder_schema import (
    ReminderSettingResponse,
    ReminderSettingUpdate,
)
from app.services.audit_service import record_audit_log


async def _get_or_init_setting(db: AsyncSession) -> ReminderSetting:
    setting = (
        await db.execute(select(ReminderSetting).where(ReminderSetting.id == 1))
    ).scalar_one_or_none()
    if setting is None:
        setting = ReminderSetting(
            id=1,
            reminder_days_threshold=settings.DEFAULT_REMINDER_DAYS,
        )
        db.add(setting)
        await db.commit()
        await db.refresh(setting)
    return setting


async def get_reminder_setting(db: AsyncSession) -> ReminderSettingResponse:
    """Return the active global expiration reminder threshold."""
    setting = await _get_or_init_setting(db)
    return ReminderSettingResponse.model_validate(setting)


async def update_reminder_setting(
    db: AsyncSession,
    *,
    payload: ReminderSettingUpdate,
    current_user: User,
) -> ReminderSettingResponse:
    """Update global reminder threshold (pemilik only) and log to audit_logs."""
    setting = await _get_or_init_setting(db)
    before_threshold = setting.reminder_days_threshold

    setting.reminder_days_threshold = payload.reminder_days_threshold
    setting.updated_by = current_user.id

    record_audit_log(
        db,
        user_id=current_user.id,
        username_snapshot=current_user.username,
        action="UPDATE",
        entity_type="reminder_setting",
        entity_id=setting.id,
        details={
            "before": {"reminder_days_threshold": before_threshold},
            "after": {"reminder_days_threshold": setting.reminder_days_threshold},
        },
    )
    await db.commit()
    await db.refresh(setting)
    return ReminderSettingResponse.model_validate(setting)
