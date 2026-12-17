from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "RevSignal API"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = (
        "postgresql+psycopg://revsignal:change-me-local-only@localhost:5434/revsignal"
    )
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"
    serper_api_key: str = ""
    research_provider_timeout_seconds: float = 12.0
    research_provider_max_retries: int = 2
    research_results_per_query: int = 8
    research_max_queries: int = 4
    model_config = SettingsConfigDict(env_file="../.env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
