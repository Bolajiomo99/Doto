"""Settings, read from the environment or a local .env file."""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["development", "production"] = "development"
    app_base_url: str = "http://localhost:8000"
    app_secret_key: str
    supabase_url: str
    supabase_publishable_key: str

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @model_validator(mode="after")
    def check(self) -> "Settings":
        self.app_base_url = self.app_base_url.rstrip("/")
        self.supabase_url = self.supabase_url.rstrip("/")
        if len(self.app_secret_key) < 32:
            raise ValueError("APP_SECRET_KEY must be at least 32 characters. See .env.example.")
        if self.supabase_publishable_key.startswith("sb_secret_"):
            raise ValueError(
                "SUPABASE_PUBLISHABLE_KEY holds a secret key. Use the one starting sb_publishable_."
            )
        if self.is_production and not (
            self.app_base_url.startswith("https://") and self.supabase_url.startswith("https://")
        ):
            raise ValueError("In production APP_BASE_URL and SUPABASE_URL must start with https://")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
