from collections.abc import AsyncGenerator
import os

# Ensure required settings are present before importing app modules
os.environ.setdefault("POSTGRES_USER", "test_user")
os.environ.setdefault("POSTGRES_PASSWORD", "test_pass")
os.environ.setdefault("POSTGRES_DB", "test_db")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("APP_BASE_URL", "http://testserver")
os.environ.setdefault("API_V1_PREFIX", "/api/v1")
os.environ.setdefault("CORS_ORIGINS", "http://testserver")
os.environ.setdefault("APP_TIMEZONE", "Asia/Jakarta")
os.environ.setdefault("JWT_SECRET_KEY", "test_jwt_secret_key_for_pytest_only_32chars")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
os.environ.setdefault("MAX_LOGIN_ATTEMPTS", "5")
os.environ.setdefault("LOGIN_LOCKOUT_MINUTES", "15")
os.environ.setdefault("RATE_LIMIT_LOGIN_PER_MINUTE", "15")
os.environ.setdefault("RATE_LIMIT_GENERAL_PER_MINUTE", "100")
os.environ.setdefault("DEFAULT_REMINDER_DAYS", "3")
os.environ.setdefault("PEMILIK_USERNAME", "pemilik")
os.environ.setdefault("PEMILIK_PASSWORD", "PemilikTest!2026")
os.environ.setdefault("KARYAWAN_USERNAME", "karyawan")
os.environ.setdefault("KARYAWAN_PASSWORD", "KaryawanTest!2026")

from httpx import ASGITransport, AsyncClient
import pytest
import pytest_asyncio
from sqlalchemy import event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.seed import seed_initial_data
from app.main import create_app
import app.models  # noqa: F401


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(_type, _compiler, **_kw) -> str:
    """Allow PostgreSQL JSONB columns to compile as JSON in SQLite tests."""
    return "JSON"


@pytest_asyncio.fixture()
async def test_engine():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture()
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        await seed_initial_data(session)
        yield session


@pytest_asyncio.fixture()
async def client(test_engine) -> AsyncGenerator[AsyncClient, None]:
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_factory() as seed_session:
        await seed_initial_data(seed_session)

    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


async def login_and_get_token(
    client: AsyncClient,
    username: str,
    password: str,
    *,
    client_ip: str = "127.0.0.10",
) -> str:
    """Helper to authenticate via /api/v1/auth/login and return Bearer token."""
    resp = await client.post(
        f"{settings.API_V1_PREFIX}/auth/login",
        data={"username": username, "password": password},
        headers={"X-Forwarded-For": client_ip},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]
