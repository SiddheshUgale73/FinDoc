import os
from typing import Any, Dict, Optional
from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_ignore_empty=True, extra="ignore"
    )

    PROJECT_NAME: str = "Financial Document Management System"
    API_V1_STR: str = "/api/v1"

    # Security
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # SQLite Database Connection
    DATABASE_URL: str = "sqlite+aiosqlite:///./findoc_db.db"

    @computed_field
    @property
    def ASYNC_DATABASE_URI(self) -> str:
        """Alias property to preserve PostgreSQL backward compatibility with engine layers."""
        return self.DATABASE_URL

    # Qdrant Vector DB
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333

    @computed_field
    @property
    def QDRANT_URL(self) -> str:
        return f"http://{self.QDRANT_HOST}:{self.QDRANT_PORT}"


settings = Settings()
