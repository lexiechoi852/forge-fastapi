import uuid
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, status
import jwt

from app.core.config import settings

from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient



NEON_AUTH_BASE_URL = settings.NEON_AUTH_BASE_URL
NEON_AUTH_JWKS_URL = settings.NEON_AUTH_JWKS_URL

if not NEON_AUTH_BASE_URL:
    raise RuntimeError("NEON_AUTH_BASE_URL is not set")

if not NEON_AUTH_JWKS_URL:
    raise RuntimeError("NEON_AUTH_JWKS_URL is not set")

_base_url = urlsplit(NEON_AUTH_BASE_URL)
NEON_AUTH_ISSUER = f"{_base_url.scheme}://{_base_url.netloc}"

jwks_client = PyJWKClient(NEON_AUTH_JWKS_URL)

security = HTTPBearer()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials

    try:
        signing_key = jwks_client.get_signing_key_from_jwt(token)

        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["EdDSA"],
            issuer=NEON_AUTH_ISSUER,
            audience=NEON_AUTH_ISSUER,
        )

    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )

    try:
        user_id = uuid.UUID(str(payload.get("sub", "")))
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token does not contain a valid user ID",
        )

    # Authorisation: a valid token proves who you are, not that this API is yours to use.
    if settings.ALLOWED_USER_IDS and user_id not in settings.ALLOWED_USER_IDS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is not allowed to use Forge",
        )

    return {"id": user_id}