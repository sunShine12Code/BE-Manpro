from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.controllers import batch_controller
from app.core.database import get_db
from app.core.security import get_current_pemilik, get_current_user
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

router = APIRouter(prefix="/batches", tags=["Stock Batches"])


@router.get("/monitoring", response_model=StandardResponse[MonitoringSummaryResponse])
async def get_monitoring_summary(
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> StandardResponse[MonitoringSummaryResponse]:
    """Get expiration monitoring summary and active reminder lists (pemilik & karyawan)."""
    return await batch_controller.get_monitoring_summary(db)


@router.get("", response_model=StandardResponse[BatchListData])
async def list_batches(
    ingredient_id: Optional[int] = Query(default=None, ge=1),
    status_filter: Optional[ExpirationStatus] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> StandardResponse[BatchListData]:
    """List stock batches ordered by expiry_date ASC (FEFO) with status filtering."""
    return await batch_controller.list_batches(
        db,
        ingredient_id=ingredient_id,
        status_filter=status_filter,
        page=page,
        limit=limit,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponse[BatchResponse],
)
async def create_batch(
    payload: BatchCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StandardResponse[BatchResponse]:
    """Create a separate stock batch with its own quantity and expiry date."""
    return await batch_controller.create_batch(
        db, payload=payload, current_user=current_user
    )


@router.put("/{batch_id}", response_model=StandardResponse[BatchResponse])
async def update_batch(
    batch_id: int,
    payload: BatchUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StandardResponse[BatchResponse]:
    """Update a stock batch's quantity, expiry date, or notes."""
    return await batch_controller.update_batch(
        db, batch_id=batch_id, payload=payload, current_user=current_user
    )


@router.delete("/{batch_id}", response_model=StandardResponse[None])
async def delete_batch(
    batch_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_pemilik),
) -> StandardResponse[None]:
    """Delete a stock batch (owner/pemilik only)."""
    return await batch_controller.delete_batch(
        db, batch_id=batch_id, current_user=current_user
    )
