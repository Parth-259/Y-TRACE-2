"""Application settings, loaded from environment / .env (Pydantic Settings)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database: SQLite by default so the app runs with no external services.
    database_url: str = "sqlite:///./ytrace.db"

    # Auth
    secret_key: str = "change-this-in-production-please-0123456789"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    # Pipeline: "sync" (in-process) or "celery"
    pipeline_mode: str = "sync"
    redis_url: str = "redis://localhost:6379/0"

    # Storage
    upload_dir: str = "./uploads"
    max_upload_mb: int = 50

    # Court API
    ecourts_api_url: str = "https://mock.ecourts.gov.in/api"
    ecourts_api_key: str = "dev-key-replace-in-prod"

    # Seeding
    seed_db: bool = True

    @property
    def upload_path(self) -> Path:
        p = BASE_DIR / self.upload_dir.lstrip("./")
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def reports_path(self) -> Path:
        p = BASE_DIR / "reports_out"
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
