from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.controllers import reminder_controller
from app.core.database import get_db
from app.core.security import get_current_pemilik, get_current_user
from app.models.user_model import User
from app.schemas.common_schema import StandardResponse
from app.schemas.reminder_schema import (
    ReminderSettingResponse,
    ReminderSettingUpdate,
)

router = APIRouter(prefix="/reminder-settings", tags=["Reminder Settings"])


@router.get("", response_model=StandardResponse[ReminderSettingResponse])
async def get_reminder_setting(
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> StandardResponse[ReminderSettingResponse]:
    """Get active global expiration reminder day threshold (pemilik & karyawan)."""
    return await reminder_controller.get_reminder_setting(db)


@router.put("", response_model=StandardResponse[ReminderSettingResponse])
async def update_reminder_setting(
    payload: ReminderSettingUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_pemilik),
) -> StandardResponse[ReminderSettingResponse]:
    """Update global expiration reminder day threshold (owner/pemilik only)."""
    return await reminder_controller.update_reminder_setting(
        db, payload=payload, current_user=current_user
    )
