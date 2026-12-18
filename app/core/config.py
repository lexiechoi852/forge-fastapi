import uuid
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

LOCAL_FRONTEND_ORIGINS = ["http://localhost:5173", "http://localhost:5174"]


class Settings(BaseSettings):
    DATABASE_URL: str

    NEON_AUTH_BASE_URL: str
    NEON_AUTH_JWKS_URL: str

    # "production" hides the API docs and opens a database connection per request.
    ENVIRONMENT: Literal["development", "production"] = "development"
    # Frontends allowed to call the API from a browser, comma-separated,
    # for example "https://forge.example.com". NoDecode: read as text, split below.
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: list(LOCAL_FRONTEND_ORIGINS)
    )

    # Accounts allowed to use the API, as comma-separated user ids. Empty: any signed-in user.
    # Production lists only the owner, so an account created elsewhere gets 403.
    ALLOWED_USER_IDS: Annotated[list[uuid.UUID], NoDecode] = Field(default_factory=list)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            # Browsers send an origin with no trailing slash, so drop one if it was typed.
            return [origin.strip().rstrip("/") for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("ALLOWED_USER_IDS", mode="before")
    @classmethod
    def split_user_ids(cls, value: object) -> object:
        if isinstance(value, str):
            return [user_id.strip() for user_id in value.split(",") if user_id.strip()]
        return value

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"


@lru_cache
def get_settings() -> Settings:
    # Values come from the environment and .env, which Pyright cannot see.
    return Settings()  # pyright: ignore[reportCallIssue]

settings = get_settings()
