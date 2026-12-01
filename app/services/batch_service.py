from datetime import date, timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.batch_model import StockBatch
from app.models.ingredient_model import Ingredient
from app.models.user_model import User
from app.schemas.batch_schema import (
    BatchCreate,
    BatchListData,
    BatchResponse,
    BatchUpdate,
    ExpirationStatus,
    MonitoringCounts,
    MonitoringSummaryResponse,
)
from app.services.audit_service import record_audit_log
from app.services.ingredient_service import (
    compute_expiration_info,
    get_active_reminder_threshold,
    get_local_today,
)


def _to_batch_response(
    batch: StockBatch,
    ingredient: Ingredient,
    threshold: int,
    today: date,
) -> BatchResponse:
    days_remaining, status_label = compute_expiration_info(
        batch.expiry_date, threshold, today
    )
    return BatchResponse(
        id=batch.id,
        ingredient_id=batch.ingredient_id,
        ingredient_name=ingredient.name,
        unit=ingredient.unit,
        batch_code=batch.batch_code,
        quantity=batch.quantity,
        expiry_date=batch.expiry_date,
        days_remaining=days_remaining,
        status=ExpirationStatus(status_label),
        notes=batch.notes,
        created_at=batch.created_at,
        updated_at=batch.updated_at,
    )


async def list_batches(
    db: AsyncSession,
    *,
    ingredient_id: Optional[int],
    status_filter: Optional[ExpirationStatus],
    page: int,
    limit: int,
) -> BatchListData:
    """List stock batches ordered FEFO (expiry_date ASC) with status filtering."""
    threshold = await get_active_reminder_threshold(db)
    today = get_local_today()

    stmt = (
        select(StockBatch, Ingredient)
        .join(Ingredient, StockBatch.ingredient_id == Ingredient.id)
        .order_by(StockBatch.expiry_date.asc(), StockBatch.id.asc())
    )
    if ingredient_id is not None:
        stmt = stmt.where(StockBatch.ingredient_id == ingredient_id)

    if status_filter is not None:
        cutoff_near = today + timedelta(days=threshold)
        if status_filter == ExpirationStatus.KEDALUWARSA:
            stmt = stmt.where(StockBatch.expiry_date < today)
        elif status_filter == ExpirationStatus.MENDEKATI_KEDALUWARSA:
            stmt = stmt.where(
                StockBatch.expiry_date >= today,
                StockBatch.expiry_date <= cutoff_near,
            )
        elif status_filter == ExpirationStatus.AMAN:
            stmt = stmt.where(StockBatch.expiry_date > cutoff_near)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = int((await db.execute(count_stmt)).scalar_one())

    offset = (page - 1) * limit
    rows = (await db.execute(stmt.offset(offset).limit(limit))).all()

    items = [
        _to_batch_response(batch, ingredient, threshold, today)
        for batch, ingredient in rows
    ]
    return BatchListData(
        items=items,
        reminder_days_threshold=threshold,
        total=total,
        page=page,
        limit=limit,
    )


async def get_monitoring_summary(db: AsyncSession) -> MonitoringSummaryResponse:
    """Aggregate expiration counts and prioritized reminder lists (FEFO)."""
    threshold = await get_active_reminder_threshold(db)
    today = get_local_today()

    rows = (
        await db.execute(
            select(StockBatch, Ingredient)
            .join(Ingredient, StockBatch.ingredient_id == Ingredient.id)
            .order_by(StockBatch.expiry_date.asc(), StockBatch.id.asc())
        )
    ).all()

    aman_count = 0
    mendekati_count = 0
    kedaluwarsa_count = 0
    expired_items: list[BatchResponse] = []
    nearing_expiry_items: list[BatchResponse] = []

    for batch, ingredient in rows:
        item = _to_batch_response(batch, ingredient, threshold, today)
        if item.status == ExpirationStatus.KEDALUWARSA:
            kedaluwarsa_count += 1
            expired_items.append(item)
        elif item.status == ExpirationStatus.MENDEKATI_KEDALUWARSA:
            mendekati_count += 1
            nearing_expiry_items.append(item)
        else:
            aman_count += 1

    return MonitoringSummaryResponse(
        reminder_days_threshold=threshold,
        summary=MonitoringCounts(
            total_batches=len(rows),
            aman_count=aman_count,
            mendekati_kedaluwarsa_count=mendekati_count,
            kedaluwarsa_count=kedaluwarsa_count,
        ),
        expired_items=expired_items,
        nearing_expiry_items=nearing_expiry_items,
    )


async def create_batch(
    db: AsyncSession, *, payload: BatchCreate, current_user: User
) -> BatchResponse:
    """Create a stock batch for an ingredient and record CREATE in audit_logs."""
    ingredient = (
        await db.execute(
            select(Ingredient).where(Ingredient.id == payload.ingredient_id)
        )
    ).scalar_one_or_none()
    if ingredient is None:
        raise BadRequestException("Invalid ingredient_id: ingredient does not exist")

    today = get_local_today()
    if payload.expiry_date < today - timedelta(days=365):
        raise BadRequestException(
            "Expiration date cannot be more than 1 year in the past"
        )

    batch = StockBatch(
        ingredient_id=payload.ingredient_id,
        batch_code=payload.batch_code,
        quantity=payload.quantity,
        expiry_date=payload.expiry_date,
        notes=payload.notes,
        created_by=current_user.id,
    )
    db.add(batch)
    await db.flush()

    record_audit_log(
        db,
        user_id=current_user.id,
        username_snapshot=current_user.username,
        action="CREATE",
        entity_type="stock_batch",
        entity_id=batch.id,
        details={
            "ingredient_id": batch.ingredient_id,
            "ingredient_name": ingredient.name,
            "batch_code": batch.batch_code,
            "quantity": str(batch.quantity),
            "expiry_date": batch.expiry_date.isoformat(),
        },
    )
    await db.commit()
    await db.refresh(batch)

    threshold = await get_active_reminder_threshold(db)
    return _to_batch_response(batch, ingredient, threshold, today)


async def update_batch(
    db: AsyncSession,
    *,
    batch_id: int,
    payload: BatchUpdate,
    current_user: User,
) -> BatchResponse:
    """Update stock batch quantity, expiry date, or notes and record audit_logs."""
    row = (
        await db.execute(
            select(StockBatch, Ingredient)
            .join(Ingredient, StockBatch.ingredient_id == Ingredient.id)
            .where(StockBatch.id == batch_id)
        )
    ).one_or_none()
    if row is None:
        raise NotFoundException("Stock batch not found")

    batch, ingredient = row
    today = get_local_today()
    if payload.expiry_date is not None and payload.expiry_date < today - timedelta(
        days=365
    ):
        raise BadRequestException(
            "Expiration date cannot be more than 1 year in the past"
        )

    before_state = {
        "batch_code": batch.batch_code,
        "quantity": str(batch.quantity),
        "expiry_date": batch.expiry_date.isoformat(),
        "notes": batch.notes,
    }

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(batch, field, value)

    after_state = {
        "batch_code": batch.batch_code,
        "quantity": str(batch.quantity),
        "expiry_date": batch.expiry_date.isoformat(),
        "notes": batch.notes,
    }

    record_audit_log(
        db,
        user_id=current_user.id,
        username_snapshot=current_user.username,
        action="UPDATE",
        entity_type="stock_batch",
        entity_id=batch.id,
        details={"before": before_state, "after": after_state},
    )
    await db.commit()
    await db.refresh(batch)

    threshold = await get_active_reminder_threshold(db)
    return _to_batch_response(batch, ingredient, threshold, today)


async def delete_batch(
    db: AsyncSession, *, batch_id: int, current_user: User
) -> None:
    """Delete a stock batch (owner/pemilik only) and record DELETE in audit_logs."""
    row = (
        await db.execute(
            select(StockBatch, Ingredient)
            .join(Ingredient, StockBatch.ingredient_id == Ingredient.id)
            .where(StockBatch.id == batch_id)
        )
    ).one_or_none()
    if row is None:
        raise NotFoundException("Stock batch not found")

    batch, ingredient = row
    record_audit_log(
        db,
        user_id=current_user.id,
        username_snapshot=current_user.username,
        action="DELETE",
        entity_type="stock_batch",
        entity_id=batch.id,
        details={
            "ingredient_id": batch.ingredient_id,
            "ingredient_name": ingredient.name,
            "batch_code": batch.batch_code,
            "quantity": str(batch.quantity),
            "expiry_date": batch.expiry_date.isoformat(),
        },
    )
    await db.delete(batch)
    await db.commit()
