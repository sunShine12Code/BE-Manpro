from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password
from app.models.reminder_model import ReminderSetting
from app.models.user_model import User


async def seed_initial_data(db: AsyncSession) -> None:
    """Idempotently seed default pemilik, karyawan, and reminder_settings row."""
    existing_user = (await db.execute(select(User.id).limit(1))).scalar_one_or_none()

    pemilik_id: int | None = None
    if existing_user is None:
        pemilik = User(
            username=settings.PEMILIK_USERNAME,
            full_name="Pemilik UMKM",
            hashed_password=hash_password(settings.PEMILIK_PASSWORD),
            role="pemilik",
            is_active=True,
        )
        karyawan = User(
            username=settings.KARYAWAN_USERNAME,
            full_name="Karyawan UMKM",
            hashed_password=hash_password(settings.KARYAWAN_PASSWORD),
            role="karyawan",
            is_active=True,
        )
        db.add_all([pemilik, karyawan])
        await db.flush()
        pemilik_id = pemilik.id
    else:
        pemilik_id = (
            await db.execute(
                select(User.id).where(User.role == "pemilik").order_by(User.id.asc()).limit(1)
            )
        ).scalar_one_or_none()

    existing_reminder = (
        await db.execute(select(ReminderSetting.id).where(ReminderSetting.id == 1))
    ).scalar_one_or_none()

    if existing_reminder is None:
        reminder_setting = ReminderSetting(
            id=1,
            reminder_days_threshold=settings.DEFAULT_REMINDER_DAYS,
            updated_by=pemilik_id,
        )
        db.add(reminder_setting)

    await db.commit()
