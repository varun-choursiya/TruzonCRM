from functools import lru_cache
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Truzon Solar CRM API"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = (
        "postgresql+psycopg://solarcrm:solarcrm_dev_password@127.0.0.1:5434/solarcrm"
    )
    REDIS_URL: str = "redis://127.0.0.1:6380/0"

    JWT_SECRET_KEY: str = "dev-only-change-in-production-truzon-solar-crm-secret-key-2026"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    DEFAULT_ORGANIZATION_NAME: str = "Truzon Solar"
    DEFAULT_ORGANIZATION_SLUG: str = "truzon-solar"
    SEED_OWNER_NAME: str = "Truzon Owner"
    SEED_OWNER_EMAIL: str = "owner@truzonsolar.com"
    SEED_OWNER_PHONE: str = "9000000000"
    SEED_OWNER_PASSWORD: str = "ChangeMe@12345"

    STORAGE_BACKEND: str = "local"
    LOCAL_STORAGE_PATH: str = "./storage"
    MAX_UPLOAD_SIZE_MB: int = 10

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return "postgresql+psycopg://" + value[len("postgres://") :]
            if value.startswith("postgresql://"):
                return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def storage_root(self) -> Path:
        return Path(self.LOCAL_STORAGE_PATH).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
