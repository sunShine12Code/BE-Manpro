from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReminderSettingUpdate(BaseModel):
    """Request payload for updating the global expiration reminder threshold."""

    reminder_days_threshold: int = Field(..., ge=0, le=365)

    @field_validator("reminder_days_threshold", mode="before")
    @classmethod
    def validate_strict_non_negative_int(cls, value: object) -> int:
        if isinstance(value, bool):
            raise ValueError("reminder_days_threshold must be an integer, not boolean")
        if isinstance(value, float):
            raise ValueError("reminder_days_threshold must be a whole integer")
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped.isdigit():
                raise ValueError(
                    "reminder_days_threshold must be a non-negative integer"
                )
            return int(stripped)
        if not isinstance(value, int):
            raise ValueError("reminder_days_threshold must be a non-negative integer")
        return value


class ReminderSettingResponse(BaseModel):
    """Global expiration reminder threshold response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    reminder_days_threshold: int
    updated_by: Optional[int] = None
    updated_at: datetime
