from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictException, NotFoundException
from app.models.batch_model import StockBatch
from app.models.ingredient_model import Ingredient
from app.models.reminder_model import ReminderSetting
from app.models.user_model import User
from app.schemas.common_schema import PaginatedData
from app.schemas.ingredient_schema import (
    IngredientBatchItem,
    IngredientCreate,
    IngredientDetailResponse,
    IngredientResponse,
    IngredientUpdate,
)
from app.services.audit_service import record_audit_log


def get_local_today() -> date:
    """Return today's date in the configured application timezone."""
    return datetime.now(ZoneInfo(settings.APP_TIMEZONE)).date()


def compute_expiration_info(
    expiry_date: date, threshold: int, today: Optional[date] = None
) -> tuple[int, str]:
    """Compute days_remaining and deterministic expiration status (AC-09)."""
    ref_today = today or get_local_today()
    days_remaining = (expiry_date - ref_today).days
    if days_remaining < 0:
        status_label = "KEDALUWARSA"
    elif days_remaining <= threshold:
        status_label = "MENDEKATI_KEDALUWARSA"
    else:
        status_label = "AMAN"
    return days_remaining, status_label


async def get_active_reminder_threshold(db: AsyncSession) -> int:
    """Fetch active global reminder_days_threshold, falling back to config default."""
    threshold = (
        await db.execute(
            select(ReminderSetting.reminder_days_threshold)
            .where(ReminderSetting.id == 1)
            .limit(1)
        )
    ).scalar_one_or_none()
    return threshold if threshold is not None else settings.DEFAULT_REMINDER_DAYS


async def _get_ingredient_aggregates(
    db: AsyncSession, ingredient_id: int
) -> tuple[Decimal, int]:
    row = (
        await db.execute(
            select(
                func.coalesce(func.sum(StockBatch.quantity), 0),
                func.count(StockBatch.id),
            ).where(StockBatch.ingredient_id == ingredient_id)
        )
    ).one()
    return Decimal(row[0]), int(row[1])


async def list_ingredients(
    db: AsyncSession,
    *,
    search: Optional[str],
    page: int,
    limit: int,
) -> PaginatedData[IngredientResponse]:
    """Return paginated master ingredients ordered by name ASC with stock totals."""
    filters = []
    if search and search.strip():
        filters.append(Ingredient.name.ilike(f"%{search.strip()}%"))

    total_stmt = select(func.count(Ingredient.id))
    if filters:
        total_stmt = total_stmt.where(*filters)
    total = int((await db.execute(total_stmt)).scalar_one())

    offset = (page - 1) * limit
    stmt = (
        select(
            Ingredient,
            func.coalesce(func.sum(StockBatch.quantity), 0).label("total_quantity"),
            func.count(StockBatch.id).label("batch_count"),
        )
        .outerjoin(StockBatch, StockBatch.ingredient_id == Ingredient.id)
        .group_by(Ingredient.id)
        .order_by(Ingredient.name.asc())
        .offset(offset)
        .limit(limit)
    )
    if filters:
        stmt = stmt.where(*filters)

    rows = (await db.execute(stmt)).all()
    items = [
        IngredientResponse(
            id=ing.id,
            name=ing.name,
            unit=ing.unit,
            description=ing.description,
            total_quantity=Decimal(total_qty),
            batch_count=int(batch_cnt),
            created_at=ing.created_at,
            updated_at=ing.updated_at,
        )
        for ing, total_qty, batch_cnt in rows
    ]
    return PaginatedData(items=items, total=total, page=page, limit=limit)


async def get_ingredient_detail(
    db: AsyncSession, *, ingredient_id: int
) -> IngredientDetailResponse:
    """Fetch a single ingredient along with its FEFO-ordered stock batches."""
    ingredient = (
        await db.execute(select(Ingredient).where(Ingredient.id == ingredient_id))
    ).scalar_one_or_none()
    if ingredient is None:
        raise NotFoundException("Ingredient not found")

    batches = (
        await db.execute(
            select(StockBatch)
            .where(StockBatch.ingredient_id == ingredient_id)
            .order_by(StockBatch.expiry_date.asc(), StockBatch.id.asc())
        )
    ).scalars().all()

    threshold = await get_active_reminder_threshold(db)
    today = get_local_today()

    total_quantity = Decimal("0.00")
    batch_items: list[IngredientBatchItem] = []
    for batch in batches:
        total_quantity += batch.quantity
        days_remaining, status_label = compute_expiration_info(
            batch.expiry_date, threshold, today
        )
        batch_items.append(
            IngredientBatchItem(
                id=batch.id,
                batch_code=batch.batch_code,
                quantity=batch.quantity,
                expiry_date=batch.expiry_date,
                days_remaining=days_remaining,
                status=status_label,
                notes=batch.notes,
                created_at=batch.created_at,
            )
        )

    return IngredientDetailResponse(
        id=ingredient.id,
        name=ingredient.name,
        unit=ingredient.unit,
        description=ingredient.description,
        total_quantity=total_quantity,
        batches=batch_items,
        created_at=ingredient.created_at,
        updated_at=ingredient.updated_at,
    )


async def create_ingredient(
    db: AsyncSession, *, payload: IngredientCreate, current_user: User
) -> IngredientResponse:
    """Create a master ingredient (case-insensitive unique name) and log to audit_logs."""
    existing = (
        await db.execute(
            select(Ingredient.id).where(func.lower(Ingredient.name) == payload.name.lower())
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictException(f"Ingredient '{payload.name}' already exists")

    ingredient = Ingredient(
        name=payload.name,
        unit=payload.unit,
        description=payload.description,
    )
    db.add(ingredient)
    await db.flush()

    record_audit_log(
        db,
        user_id=current_user.id,
        username_snapshot=current_user.username,
        action="CREATE",
        entity_type="ingredient",
        entity_id=ingredient.id,
        details={
            "name": ingredient.name,
            "unit": ingredient.unit,
            "description": ingredient.description,
        },
    )
    await db.commit()
    await db.refresh(ingredient)

    return IngredientResponse(
        id=ingredient.id,
        name=ingredient.name,
        unit=ingredient.unit,
        description=ingredient.description,
        total_quantity=Decimal("0.00"),
        batch_count=0,
        created_at=ingredient.created_at,
        updated_at=ingredient.updated_at,
    )


async def update_ingredient(
    db: AsyncSession,
    *,
    ingredient_id: int,
    payload: IngredientUpdate,
    current_user: User,
) -> IngredientResponse:
    """Update a master ingredient and record before/after snapshot in audit_logs."""
    ingredient = (
        await db.execute(select(Ingredient).where(Ingredient.id == ingredient_id))
    ).scalar_one_or_none()
    if ingredient is None:
        raise NotFoundException("Ingredient not found")

    if payload.name is not None and payload.name.lower() != ingredient.name.lower():
        conflict = (
            await db.execute(
                select(Ingredient.id).where(
                    func.lower(Ingredient.name) == payload.name.lower(),
                    Ingredient.id != ingredient_id,
                )
            )
        ).scalar_one_or_none()
        if conflict is not None:
            raise ConflictException(f"Ingredient '{payload.name}' already exists")

    before_state = {
        "name": ingredient.name,
        "unit": ingredient.unit,
        "description": ingredient.description,
    }

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(ingredient, field, value)

    after_state = {
        "name": ingredient.name,
        "unit": ingredient.unit,
        "description": ingredient.description,
    }

    record_audit_log(
        db,
        user_id=current_user.id,
        username_snapshot=current_user.username,
        action="UPDATE",
        entity_type="ingredient",
        entity_id=ingredient.id,
        details={"before": before_state, "after": after_state},
    )
    await db.commit()
    await db.refresh(ingredient)

    total_qty, batch_cnt = await _get_ingredient_aggregates(db, ingredient.id)
    return IngredientResponse(
        id=ingredient.id,
        name=ingredient.name,
        unit=ingredient.unit,
        description=ingredient.description,
        total_quantity=total_qty,
        batch_count=batch_cnt,
        created_at=ingredient.created_at,
        updated_at=ingredient.updated_at,
    )


async def delete_ingredient(
    db: AsyncSession, *, ingredient_id: int, current_user: User
) -> None:
    """Delete a master ingredient (cascading to batches) and record DELETE audit log."""
    ingredient = (
        await db.execute(select(Ingredient).where(Ingredient.id == ingredient_id))
    ).scalar_one_or_none()
    if ingredient is None:
        raise NotFoundException("Ingredient not found")

    batch_count = int(
        (
            await db.execute(
                select(func.count(StockBatch.id)).where(
                    StockBatch.ingredient_id == ingredient_id
                )
            )
        ).scalar_one()
    )

    record_audit_log(
        db,
        user_id=current_user.id,
        username_snapshot=current_user.username,
        action="DELETE",
        entity_type="ingredient",
        entity_id=ingredient.id,
        details={
            "name": ingredient.name,
            "unit": ingredient.unit,
            "cascaded_batches": batch_count,
        },
    )
    await db.delete(ingredient)
    await db.commit()
