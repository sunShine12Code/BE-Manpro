from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.controllers import ingredient_controller
from app.core.database import get_db
from app.core.security import get_current_pemilik, get_current_user
from app.models.user_model import User
from app.schemas.common_schema import PaginatedData, StandardResponse
from app.schemas.ingredient_schema import (
    IngredientCreate,
    IngredientDetailResponse,
    IngredientResponse,
    IngredientUpdate,
)

router = APIRouter(prefix="/ingredients", tags=["Master Ingredients"])


@router.get("", response_model=StandardResponse[PaginatedData[IngredientResponse]])
async def list_ingredients(
    search: Optional[str] = Query(default=None, max_length=150),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> StandardResponse[PaginatedData[IngredientResponse]]:
    """List master ingredients with optional search and pagination."""
    return await ingredient_controller.list_ingredients(
        db, search=search, page=page, limit=limit
    )


@router.get(
    "/{ingredient_id}", response_model=StandardResponse[IngredientDetailResponse]
)
async def get_ingredient_detail(
    ingredient_id: int,
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> StandardResponse[IngredientDetailResponse]:
    """Get a single master ingredient along with its stock batches."""
    return await ingredient_controller.get_ingredient_detail(
        db, ingredient_id=ingredient_id
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponse[IngredientResponse],
)
async def create_ingredient(
    payload: IngredientCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StandardResponse[IngredientResponse]:
    """Create a new master ingredient (pemilik & karyawan)."""
    return await ingredient_controller.create_ingredient(
        db, payload=payload, current_user=current_user
    )


@router.put("/{ingredient_id}", response_model=StandardResponse[IngredientResponse])
async def update_ingredient(
    ingredient_id: int,
    payload: IngredientUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StandardResponse[IngredientResponse]:
    """Update an existing master ingredient (pemilik & karyawan)."""
    return await ingredient_controller.update_ingredient(
        db, ingredient_id=ingredient_id, payload=payload, current_user=current_user
    )


@router.delete("/{ingredient_id}", response_model=StandardResponse[None])
async def delete_ingredient(
    ingredient_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_pemilik),
) -> StandardResponse[None]:
    """Delete a master ingredient and its batches (owner/pemilik only)."""
    return await ingredient_controller.delete_ingredient(
        db, ingredient_id=ingredient_id, current_user=current_user
    )
