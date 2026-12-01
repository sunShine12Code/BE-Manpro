from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.user_model import User


class ReminderSetting(Base):
    """ORM model for global expiration reminder day threshold configuration."""

    __tablename__ = "reminder_settings"
    __table_args__ = (
        CheckConstraint(
            "reminder_days_threshold >= 0", name="ck_reminder_settings_threshold"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reminder_days_threshold: Mapped[int] = mapped_column(
        Integer, nullable=False, default=3, server_default=text("3")
    )
    updated_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    updater: Mapped[Optional["User"]] = relationship("User", foreign_keys=[updated_by])
