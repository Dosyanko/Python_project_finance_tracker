from pathlib import Path
from typing import Literal

from pydantic import Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Finance Tracker"
    app_env: Literal["development", "production", "testing"] = "development"
    debug: bool = False

    secret_key: str = Field(..., min_length=32)
    session_max_age: int = 60 * 60 * 24 * 7

    database_url: PostgresDsn

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def session_https_only(self) -> bool:
        return self.app_env == "production"


settings = Settings()