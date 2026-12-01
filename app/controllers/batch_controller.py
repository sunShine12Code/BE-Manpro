from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_model import User
from app.schemas.batch_schema import (
    BatchCreate,
    BatchListData,
    BatchResponse,
    BatchUpdate,
    ExpirationStatus,
    MonitoringSummaryResponse,
)
from app.schemas.common_schema import StandardResponse
from app.services import batch_service


async def list_batches(
    db: AsyncSession,
    *,
    ingredient_id: Optional[int],
    status_filter: Optional[ExpirationStatus],
    page: int,
    limit: int,
) -> StandardResponse[BatchListData]:
    data = await batch_service.list_batches(
        db,
        ingredient_id=ingredient_id,
        status_filter=status_filter,
        page=page,
        limit=limit,
    )
    return StandardResponse(
        success=True,
        message="Stock batches retrieved successfully",
        data=data,
    )


async def get_monitoring_summary(
    db: AsyncSession,
) -> StandardResponse[MonitoringSummaryResponse]:
    data = await batch_service.get_monitoring_summary(db)
    return StandardResponse(
        success=True,
        message="Expiration monitoring summary retrieved successfully",
        data=data,
    )


async def create_batch(
    db: AsyncSession, *, payload: BatchCreate, current_user: User
) -> StandardResponse[BatchResponse]:
    data = await batch_service.create_batch(
        db, payload=payload, current_user=current_user
    )
    return StandardResponse(
        success=True,
        message="Stock batch created successfully",
        data=data,
    )


async def update_batch(
    db: AsyncSession,
    *,
    batch_id: int,
    payload: BatchUpdate,
    current_user: User,
) -> StandardResponse[BatchResponse]:
    data = await batch_service.update_batch(
        db, batch_id=batch_id, payload=payload, current_user=current_user
    )
    return StandardResponse(
        success=True,
        message="Stock batch updated successfully",
        data=data,
    )


async def delete_batch(
    db: AsyncSession, *, batch_id: int, current_user: User
) -> StandardResponse[None]:
    await batch_service.delete_batch(
        db, batch_id=batch_id, current_user=current_user
    )
    return StandardResponse(
        success=True,
        message="Stock batch deleted successfully",
        data=None,
    )
