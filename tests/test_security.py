import base64
import datetime
import hashlib
import hmac
import json
import uuid

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from app.core import security
from tests.conftest import ISSUER


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def get_workouts(client, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.get("/workouts", headers=headers)


def test_valid_token_is_accepted_and_scoped_to_its_user(client, make_token, requested_user_ids):
    user_id = uuid.uuid4()

    response = get_workouts(client, make_token(sub=str(user_id)))

    assert response.status_code == 200
    assert response.json() == []
    assert requested_user_ids == [user_id]


def test_missing_token_is_rejected(client, requested_user_ids):
    assert get_workouts(client).status_code == 401
    assert requested_user_ids == []


def test_tampered_signature_is_rejected(client, make_token):
    header, payload, signature = make_token().split(".")
    flipped = "A" if signature[10] != "A" else "B"
    tampered = f"{header}.{payload}.{signature[:10]}{flipped}{signature[11:]}"

    assert get_workouts(client, tampered).status_code == 401


def test_edited_sub_with_original_signature_is_rejected(client, make_token):
    header, payload, signature = make_token().split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload + "=="))
    claims["sub"] = str(uuid.uuid4())
    forged = f"{header}.{b64url(json.dumps(claims).encode())}.{signature}"

    assert get_workouts(client, forged).status_code == 401


def test_token_from_another_issuer_is_rejected(client, make_token):
    assert get_workouts(client, make_token(iss="https://other.neonauth.example")).status_code == 401


def test_token_for_another_audience_is_rejected(client, make_token):
    assert get_workouts(client, make_token(aud="https://another-api.example")).status_code == 401


def test_expired_token_is_rejected(client, make_token):
    past = datetime.datetime.now(datetime.UTC) - datetime.timedelta(minutes=1)

    assert get_workouts(client, make_token(exp=past)).status_code == 401


def test_non_uuid_sub_is_rejected(client, make_token):
    assert get_workouts(client, make_token(sub="not-a-uuid")).status_code == 401


def test_token_signed_with_a_different_key_is_rejected(client, make_token):
    attacker_key = Ed25519PrivateKey.generate()

    assert get_workouts(client, make_token(key=attacker_key)).status_code == 401


def test_hs256_token_signed_with_the_public_key_is_rejected(client, neon_key):
    public_pem = neon_key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    now = int(datetime.datetime.now(datetime.UTC).timestamp())
    header = b64url(json.dumps({"alg": "HS256", "typ": "JWT", "kid": "test"}).encode())
    payload = b64url(
        json.dumps(
            {"sub": str(uuid.uuid4()), "iss": ISSUER, "aud": ISSUER, "iat": now, "exp": now + 900}
        ).encode()
    )
    signature = hmac.new(public_pem, f"{header}.{payload}".encode(), hashlib.sha256).digest()

    assert get_workouts(client, f"{header}.{payload}.{b64url(signature)}").status_code == 401


def test_allowed_user_is_accepted_when_an_allowlist_is_set(client, make_token, requested_user_ids, monkeypatch):
    owner = uuid.uuid4()
    monkeypatch.setattr(security.settings, "ALLOWED_USER_IDS", [owner])

    response = get_workouts(client, make_token(sub=str(owner)))

    assert response.status_code == 200
    assert requested_user_ids == [owner]


def test_other_signed_in_user_is_forbidden_when_an_allowlist_is_set(client, make_token, requested_user_ids, monkeypatch):
    monkeypatch.setattr(security.settings, "ALLOWED_USER_IDS", [uuid.uuid4()])

    response = get_workouts(client, make_token(sub=str(uuid.uuid4())))

    assert response.status_code == 403
    assert requested_user_ids == []


def test_any_signed_in_user_is_accepted_when_the_allowlist_is_empty(client, make_token, requested_user_ids):
    user_id = uuid.uuid4()

    assert get_workouts(client, make_token(sub=str(user_id))).status_code == 200
    assert requested_user_ids == [user_id]
