import asyncio
from collections import defaultdict, deque
import time

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.config import settings
from app.schemas.common_schema import ErrorDetail, ErrorResponse


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window IP rate limiter for login and general API v1 endpoints (SB-08)."""

    def __init__(self, app) -> None:
        super().__init__(app)
        self._requests: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()
        self._window_seconds = 60.0

    @staticmethod
    def _extract_client_ip(request: Request) -> str:
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        if request.client and request.client.host:
            return request.client.host
        return "unknown"

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        path = request.url.path
        api_prefix = settings.API_V1_PREFIX

        if not path.startswith(api_prefix):
            return await call_next(request)

        login_path = f"{api_prefix}/auth/login"
        if path == login_path and request.method == "POST":
            bucket = "login"
            limit = settings.RATE_LIMIT_LOGIN_PER_MINUTE
        else:
            bucket = "general"
            limit = settings.RATE_LIMIT_GENERAL_PER_MINUTE

        client_ip = self._extract_client_ip(request)
        key = (client_ip, bucket)
        now = time.monotonic()
        cutoff = now - self._window_seconds

        async with self._lock:
            timestamps = self._requests[key]
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            if len(timestamps) >= limit:
                payload = ErrorResponse(
                    success=False,
                    error=ErrorDetail(
                        code="RATE_LIMIT_EXCEEDED",
                        message="Too many requests. Please try again later.",
                    ),
                )
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content=payload.model_dump(),
                )

            timestamps.append(now)

        return await call_next(request)
