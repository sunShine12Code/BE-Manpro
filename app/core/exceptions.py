import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.common_schema import ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)


class AppBaseException(Exception):
    """Base domain exception mapped to the standardized API error envelope."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        code: str = "BAD_REQUEST",
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.code = code
        super().__init__(message)


class BadRequestException(AppBaseException):
    """Raised for invalid business-logic inputs (HTTP 400)."""

    def __init__(self, message: str = "Bad request", code: str = "BAD_REQUEST") -> None:
        super().__init__(message=message, status_code=status.HTTP_400_BAD_REQUEST, code=code)


class UnauthorizedException(AppBaseException):
    """Raised for missing, malformed, or invalid authentication (HTTP 401)."""

    def __init__(
        self, message: str = "Authentication required", code: str = "UNAUTHORIZED"
    ) -> None:
        super().__init__(message=message, status_code=status.HTTP_401_UNAUTHORIZED, code=code)


class ForbiddenException(AppBaseException):
    """Raised for insufficient role permissions or locked/inactive accounts (HTTP 403)."""

    def __init__(self, message: str = "Access forbidden", code: str = "FORBIDDEN") -> None:
        super().__init__(message=message, status_code=status.HTTP_403_FORBIDDEN, code=code)


class NotFoundException(AppBaseException):
    """Raised when a requested resource does not exist (HTTP 404)."""

    def __init__(
        self, message: str = "Resource not found", code: str = "RESOURCE_NOT_FOUND"
    ) -> None:
        super().__init__(message=message, status_code=status.HTTP_404_NOT_FOUND, code=code)


class ConflictException(AppBaseException):
    """Raised on unique constraint or resource state conflicts (HTTP 409)."""

    def __init__(
        self, message: str = "Resource already exists", code: str = "RESOURCE_CONFLICT"
    ) -> None:
        super().__init__(message=message, status_code=status.HTTP_409_CONFLICT, code=code)


class RateLimitException(AppBaseException):
    """Raised when a client exceeds the sliding-window request limit (HTTP 429)."""

    def __init__(
        self,
        message: str = "Too many requests. Please try again later.",
        code: str = "RATE_LIMIT_EXCEEDED",
    ) -> None:
        super().__init__(
            message=message, status_code=status.HTTP_429_TOO_MANY_REQUESTS, code=code
        )


def _build_error_response(status_code: int, code: str, message: str) -> JSONResponse:
    """Serialize an error response using the canonical ErrorResponse envelope."""
    payload = ErrorResponse(
        success=False,
        error=ErrorDetail(code=code, message=message),
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump())


async def app_exception_handler(_request: Request, exc: AppBaseException) -> JSONResponse:
    """Handle custom domain exceptions."""
    return _build_error_response(
        status_code=exc.status_code,
        code=exc.code,
        message=exc.message,
    )


async def http_exception_handler(
    _request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """Normalize FastAPI/Starlette HTTPException into the standard error envelope."""
    status_code_map = {
        status.HTTP_400_BAD_REQUEST: "BAD_REQUEST",
        status.HTTP_401_UNAUTHORIZED: "UNAUTHORIZED",
        status.HTTP_403_FORBIDDEN: "FORBIDDEN",
        status.HTTP_404_NOT_FOUND: "RESOURCE_NOT_FOUND",
        status.HTTP_409_CONFLICT: "RESOURCE_CONFLICT",
        status.HTTP_422_UNPROCESSABLE_ENTITY: "VALIDATION_ERROR",
        status.HTTP_429_TOO_MANY_REQUESTS: "RATE_LIMIT_EXCEEDED",
    }
    code = status_code_map.get(exc.status_code, "HTTP_ERROR")
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return _build_error_response(status_code=exc.status_code, code=code, message=message)


async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Format Pydantic/FastAPI request validation errors without exposing internals."""
    errors = exc.errors()
    if errors:
        first_err = errors[0]
        loc = " -> ".join(str(part) for part in first_err.get("loc", []) if part != "body")
        msg = first_err.get("msg", "Invalid input")
        message = f"{loc}: {msg}" if loc else msg
    else:
        message = "Validation error"
    return _build_error_response(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        code="VALIDATION_ERROR",
        message=message,
    )


async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Catch-all handler returning a sanitized 500 error without stack traces."""
    logger.exception("Unhandled server exception: %s", exc)
    return _build_error_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        code="INTERNAL_ERROR",
        message="An unexpected internal error occurred",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register all global exception handlers on the FastAPI application."""
    app.add_exception_handler(AppBaseException, app_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
