from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import parse_strict_iso_date, sanitize_text


class ExpirationStatus(str, Enum):
    """Deterministic expiration classification statuses (AC-09)."""

    AMAN = "AMAN"
    MENDEKATI_KEDALUWARSA = "MENDEKATI_KEDALUWARSA"
    KEDALUWARSA = "KEDALUWARSA"


def _validate_non_negative_quantity(value: object) -> Decimal:
    if isinstance(value, bool):
        raise ValueError("quantity must be a non-negative number, not boolean")
    try:
        dec = Decimal(str(value))
    except Exception as exc:
        raise ValueError("quantity must be a valid decimal number") from exc
    if dec < Decimal("0"):
        raise ValueError("quantity cannot be negative")
    return dec


class BatchCreate(BaseModel):
    """Request payload for creating a stock batch with separate expiry date."""

    ingredient_id: int = Field(..., ge=1)
    batch_code: Optional[str] = Field(default=None, max_length=60)
    quantity: Decimal = Field(..., ge=Decimal("0"), max_digits=12, decimal_places=2)
    expiry_date: date
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("quantity", mode="before")
    @classmethod
    def validate_quantity(cls, value: object) -> Decimal:
        return _validate_non_negative_quantity(value)

    @field_validator("expiry_date", mode="before")
    @classmethod
    def validate_expiry_date(cls, value: object) -> date:
        return parse_strict_iso_date(value, field_name="expiry_date")

    @field_validator("batch_code")
    @classmethod
    def validate_batch_code(cls, value: Optional[str]) -> Optional[str]:
        return sanitize_text(value, field_name="batch_code", allow_empty=True)

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: Optional[str]) -> Optional[str]:
        return sanitize_text(value, field_name="notes", allow_empty=True)


class BatchUpdate(BaseModel):
    """Request payload for updating an existing stock batch."""

    batch_code: Optional[str] = Field(default=None, max_length=60)
    quantity: Optional[Decimal] = Field(
        default=None, ge=Decimal("0"), max_digits=12, decimal_places=2
    )
    expiry_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("quantity", mode="before")
    @classmethod
    def validate_quantity(cls, value: object) -> Optional[Decimal]:
        if value is None:
            return None
        return _validate_non_negative_quantity(value)

    @field_validator("expiry_date", mode="before")
    @classmethod
    def validate_expiry_date(cls, value: object) -> Optional[date]:
        if value is None:
            return None
        return parse_strict_iso_date(value, field_name="expiry_date")

    @field_validator("batch_code")
    @classmethod
    def validate_batch_code(cls, value: Optional[str]) -> Optional[str]:
        return sanitize_text(value, field_name="batch_code", allow_empty=True)

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: Optional[str]) -> Optional[str]:
        return sanitize_text(value, field_name="notes", allow_empty=True)


class BatchResponse(BaseModel):
    """Stock batch response with computed days_remaining and expiration status."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    ingredient_id: int
    ingredient_name: str
    unit: str
    batch_code: Optional[str] = None
    quantity: Decimal
    expiry_date: date
    days_remaining: int
    status: ExpirationStatus
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class BatchListData(BaseModel):
    """Paginated stock batch list including active reminder threshold."""

    items: list[BatchResponse]
    reminder_days_threshold: int
    total: int
    page: int
    limit: int


class MonitoringCounts(BaseModel):
    """Aggregated counts of batches by expiration classification."""

    total_batches: int
    aman_count: int
    mendekati_kedaluwarsa_count: int
    kedaluwarsa_count: int


class MonitoringSummaryResponse(BaseModel):
    """Expiration monitoring dashboard summary and active reminder lists."""

    reminder_days_threshold: int
    summary: MonitoringCounts
    expired_items: list[BatchResponse]
    nearing_expiry_items: list[BatchResponse]
