import uuid
from typing import Any

from fastapi.testclient import TestClient
from pydantic_settings import SettingsConfigDict
from sqlalchemy.pool import NullPool, QueuePool

from app.core.config import Settings
from app.core.database import build_engine
from app.main import create_app

REQUIRED: dict[str, Any] = {
    "DATABASE_URL": "postgresql+psycopg://test:test@localhost:5432/test",
    "NEON_AUTH_BASE_URL": "https://test.neonauth.example/neondb/auth",
    "NEON_AUTH_JWKS_URL": "https://jwks.invalid/.well-known/jwks.json",
}


class SettingsWithoutEnvFile(Settings):
    # Tests must never read the developer's own .env; environment variables still apply.
    model_config = SettingsConfigDict(env_file=None, extra="ignore")


def make_settings(**overrides: Any) -> Settings:
    return SettingsWithoutEnvFile(**(REQUIRED | overrides))


def test_settings_default_to_development_and_the_local_frontend(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    settings = make_settings()

    assert settings.ENVIRONMENT == "development"
    assert settings.CORS_ORIGINS == ["http://localhost:5173", "http://localhost:5174"]


def test_cors_origins_are_read_as_a_comma_separated_list(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", " https://forge.example.com/ , https://beta.example.com,")

    settings = make_settings()

    # Browsers send an origin without a trailing slash, so one typed in the setting is dropped.
    assert settings.CORS_ORIGINS == ["https://forge.example.com", "https://beta.example.com"]


def preflight(client, origin):
    return client.options(
        "/workouts",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )


def test_only_the_configured_origins_may_call_the_api():
    client = TestClient(create_app(make_settings(CORS_ORIGINS="https://forge.example.com")))

    allowed = preflight(client, "https://forge.example.com")
    blocked = preflight(client, "http://localhost:5173")

    assert allowed.headers.get("access-control-allow-origin") == "https://forge.example.com"
    assert "access-control-allow-origin" not in blocked.headers


def test_api_docs_are_served_in_development():
    client = TestClient(create_app(make_settings(ENVIRONMENT="development")))

    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_api_docs_are_hidden_in_production():
    client = TestClient(create_app(make_settings(ENVIRONMENT="production")))

    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_production_opens_a_fresh_connection_per_request():
    # A serverless instance can be frozen between requests, so it must not keep idle connections.
    assert isinstance(build_engine(make_settings(ENVIRONMENT="production")).pool, NullPool)


def test_development_keeps_a_connection_pool():
    assert isinstance(build_engine(make_settings(ENVIRONMENT="development")).pool, QueuePool)


def test_allowed_user_ids_default_to_everyone(monkeypatch):
    monkeypatch.delenv("ALLOWED_USER_IDS", raising=False)

    assert make_settings().ALLOWED_USER_IDS == []


def test_allowed_user_ids_are_read_as_a_comma_separated_list(monkeypatch):
    first, second = uuid.uuid4(), uuid.uuid4()
    monkeypatch.setenv("ALLOWED_USER_IDS", f" {first} ,{second},")

    assert make_settings().ALLOWED_USER_IDS == [first, second]
