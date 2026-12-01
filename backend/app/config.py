"""Application settings, loaded from environment variables (and a local .env file in development)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_JWT_SECRET = "dev-only-insecure-secret-change-me"  # noqa: S105 - rejected in production


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["development", "production", "test"] = "development"
    log_level: str = "INFO"

    # Database: SQLite for local development, PostgreSQL in production.
    database_url: str = "sqlite:///./alia.db"

    # Auth
    jwt_secret: str = _DEV_JWT_SECRET
    jwt_expiry_hours: int = 24 * 7
    cookie_secure: bool = False  # must be true in production (HTTPS)

    # Only needed when the frontend is served from a different origin.
    cors_origins: list[str] = []

    # Built React app to serve (production single-image deployment).
    frontend_dist: Path | None = None

    # AI (Google Gemini)
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    llm_timeout_seconds: int = 180
    llm_max_input_chars: int = 400_000  # per-document analysis input cap
    qa_context_chars: int = 120_000  # retrieved context per question

    # Uploads / processing
    max_upload_mb: int = 25
    max_pages: int = 500
    ocr_enabled: bool = True
    ocr_dpi: int = 300
    processing_timeout_minutes: int = 30

    # Plans and limits (per calendar month)
    free_documents_per_month: int = 5
    free_ai_requests_per_month: int = 40
    pro_documents_per_month: int = 300
    pro_ai_requests_per_month: int = 2000
    pro_price_inr: int = 499
    pro_period_days: int = 30

    # Payments (Razorpay). Billing is disabled unless both are set.
    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def ai_enabled(self) -> bool:
        return bool(self.gemini_api_key)

    @property
    def billing_enabled(self) -> bool:
        return bool(self.razorpay_key_id and self.razorpay_key_secret)

    @model_validator(mode="after")
    def _check_production_safety(self) -> "Settings":
        if self.is_production:
            if self.jwt_secret == _DEV_JWT_SECRET or len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be set to a random value of at least 32 characters in production.")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in production (serve the app over HTTPS).")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
