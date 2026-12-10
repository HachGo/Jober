import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt

from jobget.core.config import get_settings

ALGO = "HS256"


def now() -> datetime:
    return datetime.now(UTC)


def create_access_token(user_id: uuid.UUID) -> str:
    s = get_settings()
    issued = now()
    payload = {
        "sub": str(user_id),
        "typ": "access",
        "iat": issued,
        "exp": issued + timedelta(minutes=s.access_token_minutes),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm=ALGO)


def decode_access_token(token: str) -> uuid.UUID:
    """Raises jwt.PyJWTError (or ValueError) when invalid or expired."""
    payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGO])
    if payload.get("typ") != "access":
        raise jwt.InvalidTokenError("not an access token")
    return uuid.UUID(payload["sub"])


def new_refresh_token() -> str:
    # Opaque random token; only its hash is stored, so a DB leak can't be replayed.
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_sms_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"
