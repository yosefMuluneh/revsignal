from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "RevSignal API"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = (
        "postgresql+psycopg://revsignal:change-me-local-only@localhost:5434/revsignal"
    )
    redis_url: str = "redis://localhost:6380/0"
    research_job_timeout_seconds: int = Field(default=900, ge=30, le=3600)
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"
    serper_api_key: str = ""
    research_provider_timeout_seconds: float = Field(default=12.0, gt=0, le=60)
    research_provider_max_retries: int = Field(default=2, ge=0, le=5)
    research_results_per_query: int = Field(default=8, ge=1, le=20)
    research_max_queries: int = Field(default=4, ge=1, le=4)
    research_max_parallel_queries: int = Field(default=4, ge=1, le=4)
    research_max_total_candidates: int = Field(default=40, ge=1, le=80)
    research_article_fetch_enabled: bool = True
    research_article_fetch_timeout_seconds: float = Field(default=8.0, gt=0, le=30)
    research_article_max_sources: int = Field(default=6, ge=0, le=10)
    research_article_max_response_bytes: int = Field(default=1_500_000, ge=1024, le=5_000_000)
    research_article_max_redirects: int = Field(default=3, ge=0, le=5)

    model_config = SettingsConfigDict(
        env_file="../.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        if "*" in origins:
            raise ValueError("Wildcard CORS origins are not allowed with credentialed requests.")
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
