"""Application configuration.

Pattern: Singleton — the whole application must share exactly one configuration
object (DB URL, JWT secret, CORS origins...). ``get_settings()`` is memoised with
``lru_cache`` so every call returns the same instance; it is the single access
point used by the DI container (``app.core.deps``) and by infrastructure code.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="HOTEL_", env_file=".env", extra="ignore")

    app_name: str = "Hotel Management System API"
    database_url: str = f"sqlite:///{(BASE_DIR / 'hotel.db').as_posix()}"
    jwt_secret: str = "change-me-in-production-hotel-secret-key-2026"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7
    password_hash_iterations: int = 120_000
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    static_dir: Path = BASE_DIR / "static"
    upload_subdir: str = "uploads"
    max_upload_mb: int = 5
    auto_seed: bool = True
    # Hour of the day guests can check in (used for the free-cancellation window).
    check_in_hour: int = 14

    @property
    def upload_dir(self) -> Path:
        return self.static_dir / self.upload_subdir


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the single, lazily created :class:`Settings` instance."""
    return Settings()
