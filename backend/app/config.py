"""Application configuration, driven by environment variables.

All tunable limits live here so nothing is hardcoded deep in the code.
Values can be overridden via a `.env` file (see `.env.example`) or real
environment variables.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="EXCELDIFF_",
        extra="ignore",
    )

    # --- App metadata ---
    app_name: str = "ExcelDiff"
    app_version: str = "0.1.0"
    environment: str = Field(default="development")

    # --- API ---
    api_prefix: str = "/api"

    # CORS: comma-separated list of allowed origins for the frontend.
    cors_origins: list[str] = Field(
        default=["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # --- Upload limits (Sprint 2 / Sprint 10) ---
    # Max upload size in bytes (default 25 MB).
    max_upload_bytes: int = Field(default=25 * 1024 * 1024)
    allowed_extensions: list[str] = Field(
        default=[".xlsx", ".xls", ".csv", ".tsv"]
    )

    # Where temporary uploaded workbooks are stored. Relative to backend cwd
    # by default; cleaned up automatically (Sprint 10).
    temp_dir: str = Field(default="./_tmp_uploads")

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (one per process)."""
    return Settings()
