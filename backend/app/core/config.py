from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "MineWatch API"
    api_prefix: str = "/api/v1"
    database_url: str | None = None
    api_cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    log_level: str = "INFO"
    gee_project: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
