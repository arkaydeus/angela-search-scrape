"""Application configuration utilities."""

from functools import lru_cache
from typing import Optional

from pydantic import AnyHttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Centralized environment configuration."""

    # SearXNG settings with sensible defaults
    searxng_base_url: AnyHttpUrl = "http://localhost:8080"
    searxng_engines: str = ""
    searxng_language: str = "en"
    searxng_categories: str | None = None
    searxng_timeout: float = 10.0
    searxng_forwarded_for: str = "127.0.0.1"
    searxng_forwarded_proto: str = "http"
    searxng_host_header: str = "searxng:8080"
    searxng_user_agent: str = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

    # crawl4AI settings with sensible defaults
    crawl4ai_base_url: AnyHttpUrl = "http://localhost:11235"
    crawl4ai_api_key: Optional[str] = None
    crawl4ai_timeout: float = 20.0
    crawl4ai_reader_mode: bool = True

    # General settings
    max_search_results: int = 5

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="APP_",
        extra="ignore",
    )


@lru_cache
def get_settings() -> AppSettings:
    """Return cached settings instance."""

    return AppSettings()
