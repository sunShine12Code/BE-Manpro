from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import sanitize_text


class IngredientCreate(BaseModel):
    """Request payload for creating a master ingredient."""

    name: str = Field(..., min_length=1, max_length=150)
    unit: str = Field(..., min_length=1, max_length=30)
    description: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = sanitize_text(value, field_name="name", allow_empty=False)
        assert cleaned is not None
        return cleaned

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value: str) -> str:
        cleaned = sanitize_text(value, field_name="unit", allow_empty=False)
        assert cleaned is not None
        return cleaned

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: Optional[str]) -> Optional[str]:
        return sanitize_text(value, field_name="description", allow_empty=True)


class IngredientUpdate(BaseModel):
    """Request payload for updating a master ingredient."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=30)
    description: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return sanitize_text(value, field_name="name", allow_empty=False)

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return sanitize_text(value, field_name="unit", allow_empty=False)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: Optional[str]) -> Optional[str]:
        return sanitize_text(value, field_name="description", allow_empty=True)


class IngredientBatchItem(BaseModel):
    """Nested batch summary inside IngredientDetailResponse."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_code: Optional[str] = None
    quantity: Decimal
    expiry_date: date
    days_remaining: int
    status: str
    notes: Optional[str] = None
    created_at: datetime


class IngredientResponse(BaseModel):
    """Master ingredient response with aggregated stock totals."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    unit: str
    description: Optional[str] = None
    total_quantity: Decimal
    batch_count: int
    created_at: datetime
    updated_at: datetime


class IngredientDetailResponse(BaseModel):
    """Master ingredient detail response with associated stock batches."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    unit: str
    description: Optional[str] = None
    total_quantity: Decimal
    batches: list[IngredientBatchItem]
    created_at: datetime
    updated_at: datetime
