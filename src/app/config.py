from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Text-to-SQL Support Agent"
    app_env: str = "dev"
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    tenant_config_dir: Path = Path("config/tenants")



@lru_cache
def get_settings() -> Settings:
    return Settings()
