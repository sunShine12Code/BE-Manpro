from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user_model import User
from app.schemas.common_schema import PaginatedData, StandardResponse
from app.schemas.ingredient_schema import (
    IngredientCreate,
    IngredientDetailResponse,
    IngredientResponse,
    IngredientUpdate,
)
from app.services import ingredient_service


async def list_ingredients(
    db: AsyncSession,
    *,
    search: Optional[str],
    page: int,
    limit: int,
) -> StandardResponse[PaginatedData[IngredientResponse]]:
    data = await ingredient_service.list_ingredients(
        db, search=search, page=page, limit=limit
    )
    return StandardResponse(
        success=True,
        message="Ingredients retrieved successfully",
        data=data,
    )


async def get_ingredient_detail(
    db: AsyncSession, *, ingredient_id: int
) -> StandardResponse[IngredientDetailResponse]:
    data = await ingredient_service.get_ingredient_detail(
        db, ingredient_id=ingredient_id
    )
    return StandardResponse(
        success=True,
        message="Ingredient details retrieved successfully",
        data=data,
    )


async def create_ingredient(
    db: AsyncSession, *, payload: IngredientCreate, current_user: User
) -> StandardResponse[IngredientResponse]:
    data = await ingredient_service.create_ingredient(
        db, payload=payload, current_user=current_user
    )
    return StandardResponse(
        success=True,
        message="Ingredient created successfully",
        data=data,
    )


async def update_ingredient(
    db: AsyncSession,
    *,
    ingredient_id: int,
    payload: IngredientUpdate,
    current_user: User,
) -> StandardResponse[IngredientResponse]:
    data = await ingredient_service.update_ingredient(
        db, ingredient_id=ingredient_id, payload=payload, current_user=current_user
    )
    return StandardResponse(
        success=True,
        message="Ingredient updated successfully",
        data=data,
    )


async def delete_ingredient(
    db: AsyncSession, *, ingredient_id: int, current_user: User
) -> StandardResponse[None]:
    await ingredient_service.delete_ingredient(
        db, ingredient_id=ingredient_id, current_user=current_user
    )
    return StandardResponse(
        success=True,
        message="Ingredient deleted successfully",
        data=None,
    )
