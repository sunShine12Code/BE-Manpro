from functools import lru_cache
import json
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded strictly from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Database
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    DATABASE_URL: str

    # Application & URLs
    APP_BASE_URL: str
    API_V1_PREFIX: str
    CORS_ORIGINS: Annotated[list[str], NoDecode]
    APP_TIMEZONE: str

    # Authentication & Lockout (SB-01)
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int
    MAX_LOGIN_ATTEMPTS: int
    LOGIN_LOCKOUT_MINUTES: int

    # Rate Limiting (SB-08)
    RATE_LIMIT_LOGIN_PER_MINUTE: int
    RATE_LIMIT_GENERAL_PER_MINUTE: int

    # Initial Startup Seeding (SB-06)
    DEFAULT_REMINDER_DAYS: int
    PEMILIK_USERNAME: str
    PEMILIK_PASSWORD: str
    KARYAWAN_USERNAME: str
    KARYAWAN_PASSWORD: str

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """Parse comma-separated or JSON-array CORS origins into a clean list."""
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        if isinstance(value, str):
            raw = value.strip()
            if raw.startswith("["):
                parsed = json.loads(raw)
                return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in raw.split(",") if origin.strip()]
        raise ValueError("CORS_ORIGINS must be a comma-separated string or list of origins")


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()


settings = get_settings()
