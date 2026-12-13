"""Application settings, loaded from environment variables or the .env file."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App settings. DATABASE_URL is required; everything else has a default."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    log_level: str = "INFO"
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None


@lru_cache
def get_settings() -> Settings:
    """Return one cached Settings instance for the whole process."""
    return Settings()
