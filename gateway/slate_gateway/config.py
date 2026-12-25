"""Runtime configuration for SlateBI Data Gateway."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    slate_env: str = "dev"
    slate_workspace_dir: str = "./workspace"
    slate_dev_token: str = "slate_dev_token_change_me"
    slate_query_timeout_sec: int = 30
    slate_max_rows: int = 5000
    slate_max_concurrency: int = 8
    slate_allowed_origins: str = "*"

    # Dameng DM8
    dm8_host: str = ""
    dm8_port: int = 15236
    dm8_schema: str = ""
    dm8_user: str = ""
    dm8_password: str = ""
    dm8_jdbc_jar: str = ""

    # Transwarp Inceptor
    inceptor_host: str = ""
    inceptor_port: int = 10000
    inceptor_db: str = "default"
    inceptor_user: str = ""
    inceptor_password: str = ""

    @property
    def workspace_path(self) -> Path:
        return Path(self.slate_workspace_dir).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
