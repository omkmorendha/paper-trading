from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://paper:paper@localhost:5432/paper"
    quote_cache_ttl_seconds: int = 60
    pagination_default_limit: int = 50
    pagination_max_limit: int = 200
    seed_cash_balance: str = "100000.00"


@lru_cache
def get_settings() -> Settings:
    return Settings()
