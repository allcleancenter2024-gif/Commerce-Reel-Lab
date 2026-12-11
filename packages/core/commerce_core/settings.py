from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )
    storage_root: Path = Path(".local/storage")
    ffprobe_path: str = "ffprobe"
    ffmpeg_path: str = "ffmpeg"
    render_timeout_seconds: int = Field(default=240, ge=10, le=1800)
    probe_timeout_seconds: int = Field(default=15, ge=1, le=60)
    max_upload_bytes: int = Field(default=52428800, ge=1024, le=52428800)
    max_project_storage_bytes: int = Field(default=1073741824, ge=1024, le=107374182400)
    max_storage_bytes: int = Field(default=10737418240, ge=1)
    max_project_total_bytes: int = Field(default=2147483648, ge=1)
    render_reservation_bytes: int = Field(default=536870912, ge=1048576)
    max_render_workspace_bytes: int = Field(default=536870912, ge=1048576)
    min_free_storage_bytes: int = Field(default=536870912, ge=0)
    max_media_duration_ms: int = Field(default=120000, ge=1000, le=3600000)
    max_image_pixels: int = Field(default=40000000, ge=1, le=100000000)
    database_url: SecretStr
    app_env: Literal["development", "test"] = "development"
    provider_mode: Literal["mock"] = "mock"
    live_providers_enabled: bool = False
    p1_features_enabled: bool = False
    db_pool_size: int = Field(default=5, ge=1, le=20)

    @model_validator(mode="after")
    def require_workspace_reservation(self):
        if self.render_reservation_bytes < self.max_render_workspace_bytes:
            raise ValueError("Render reservation must cover the workspace limit")
        return self

    @field_validator("database_url")
    @classmethod
    def require_postgresql(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except Exception:
            raise ValueError("DATABASE_URL must be a PostgreSQL psycopg URL") from None
        if url.drivername != "postgresql+psycopg" or not url.database:
            raise ValueError("DATABASE_URL must use postgresql+psycopg and name a database")
        return value

    @field_validator("live_providers_enabled", "p1_features_enabled")
    @classmethod
    def require_disabled(cls, value: bool) -> bool:
        if value:
            raise ValueError("This feature is not implemented and must remain disabled")
        return value
