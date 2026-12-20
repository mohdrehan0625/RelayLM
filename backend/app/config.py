"""Environment-backed settings and suggested provider presets."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SUGGESTED_MODEL_PRESETS: dict[str, tuple[str, ...]] = {
    "openai": ("gpt-4o-mini",),
    "anthropic": ("claude-3-5-haiku-latest",),
    "gemini": ("gemini-2.0-flash",),
}
EFFORT_PRESETS: tuple[str, ...] = ("low", "medium", "high")


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables or a local .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    openai_api_key: str | None = Field(default=None, repr=False)
    anthropic_api_key: str | None = Field(default=None, repr=False)
    gemini_api_key: str | None = Field(default=None, repr=False)
    redis_url: str | None = None
    storage_dir: Path = Path("uploaded_docs")
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])


@lru_cache
def get_settings() -> Settings:
    """Return one cached settings instance for the application process."""
    return Settings()
