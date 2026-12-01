from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_model import User
from app.schemas.common_schema import StandardResponse
from app.schemas.reminder_schema import (
    ReminderSettingResponse,
    ReminderSettingUpdate,
)
from app.services import reminder_service


async def get_reminder_setting(
    db: AsyncSession,
) -> StandardResponse[ReminderSettingResponse]:
    data = await reminder_service.get_reminder_setting(db)
    return StandardResponse(
        success=True,
        message="Reminder settings retrieved successfully",
        data=data,
    )


async def update_reminder_setting(
    db: AsyncSession,
    *,
    payload: ReminderSettingUpdate,
    current_user: User,
) -> StandardResponse[ReminderSettingResponse]:
    data = await reminder_service.update_reminder_setting(
        db, payload=payload, current_user=current_user
    )
    return StandardResponse(
        success=True,
        message="Reminder settings updated successfully",
        data=data,
    )
