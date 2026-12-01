from typing import Generic, Optional, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class StandardResponse(BaseModel, Generic[T]):
    """Standardized success response envelope."""

    success: bool = True
    message: str
    data: Optional[T] = None


class ErrorDetail(BaseModel):
    """Structured error payload inside ErrorResponse."""

    code: str
    message: str


class ErrorResponse(BaseModel):
    """Standardized error response envelope."""

    success: bool = False
    error: ErrorDetail


class PaginatedData(BaseModel, Generic[T]):
    """Standardized paginated list container."""

    items: list[T]
    total: int
    page: int
    limit: int
