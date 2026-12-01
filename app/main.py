from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.exceptions import register_exception_handlers
from app.core.rate_limiter import RateLimitMiddleware
from app.core.seed import seed_initial_data
from app.routes import api_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Run idempotent startup seeding when the FastAPI application boots."""
    async with AsyncSessionLocal() as session:
        await seed_initial_data(session)
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app = FastAPI(
        title="Sistem Monitoring Kedaluwarsa Bahan Makanan API",
        description=(
            "Backend REST API untuk Sistem Monitoring Kedaluwarsa Bahan Makanan "
            "Berbasis Web (Studi Kasus Simulasi UMKM Makanan dan Minuman)."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    register_exception_handlers(app)

    # RateLimitMiddleware added before CORSMiddleware so CORS wraps all responses (including 429)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    return app


app = create_app()
