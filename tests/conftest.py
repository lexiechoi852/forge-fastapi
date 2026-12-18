import os

os.environ["DATABASE_URL"] = "postgresql+psycopg://test:test@localhost:5432/test"
os.environ["NEON_AUTH_BASE_URL"] = "https://test.neonauth.example/neondb/auth"
os.environ["NEON_AUTH_JWKS_URL"] = "https://jwks.invalid/.well-known/jwks.json"

import datetime
import uuid
from dataclasses import dataclass

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from app.core import security
from app.core.database import get_session
from app.main import app
from app.services import workouts

ISSUER = "https://test.neonauth.example"


@dataclass
class FakeSigningKey:
    key: object


class FakeJWKSClient:
    def __init__(self, public_key):
        self.public_key = public_key

    def get_signing_key_from_jwt(self, token):
        return FakeSigningKey(self.public_key)


@pytest.fixture(scope="session")
def neon_key():
    return Ed25519PrivateKey.generate()


@pytest.fixture
def make_token(neon_key):
    def _make(key=None, **claims):
        now = datetime.datetime.now(datetime.UTC)
        payload = {
            "sub": str(uuid.uuid4()),
            "iss": ISSUER,
            "aud": ISSUER,
            "iat": now,
            "exp": now + datetime.timedelta(minutes=15),
        } | claims
        return jwt.encode(payload, key or neon_key, algorithm="EdDSA", headers={"kid": "test"})

    return _make


@pytest.fixture
def requested_user_ids(monkeypatch):
    seen = []

    def fake_get_workouts(session, user_id):
        seen.append(user_id)
        return []

    monkeypatch.setattr(workouts, "get_workouts", fake_get_workouts)
    return seen


@pytest.fixture
def client(neon_key, monkeypatch, requested_user_ids):
    monkeypatch.setattr(security, "jwks_client", FakeJWKSClient(neon_key.public_key()))
    # Start every test open to all users, whatever the developer's own .env says.
    monkeypatch.setattr(security.settings, "ALLOWED_USER_IDS", [])
    app.dependency_overrides[get_session] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.clear()
