import asyncio
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

_hasher = PasswordHash.recommended()
_JWT_ALGORITHM = "HS256"


async def hash_password(password: str) -> str:
    """argon2 is CPU-heavy, so it runs outside the event loop."""
    return await asyncio.to_thread(_hasher.hash, password)


async def verify_password(password: str, password_hash: str) -> bool:
    return await asyncio.to_thread(_hasher.verify, password, password_hash)


async def create_access_token(subject: str) -> tuple[str, int]:
    """JWT access token (AD-5). Returns the token and its lifetime in seconds."""
    ttl = timedelta(minutes=settings.ACCESS_TOKEN_TTL_MINUTES)
    payload = {"sub": subject, "type": "access", "exp": datetime.now(UTC) + ttl}
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=_JWT_ALGORITHM)
    return token, int(ttl.total_seconds())


async def decode_access_token(token: str) -> str | None:
    """Token subject, or None if the signature, expiry or type is invalid."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[_JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None
    if payload.get("type") != "access":
        return None
    subject = payload.get("sub")
    return subject if isinstance(subject, str) else None


async def generate_node_key() -> str:
    return secrets.token_urlsafe(32)


async def hash_node_key(key: str) -> str:
    """HMAC-SHA256 with a server key (AD-5): a node key is stored only as a hash.

    A deterministic hash allows looking a node up by its key (nodes.api_key_hash UNIQUE).
    """
    return hmac.new(settings.SECRET_KEY.encode(), key.encode(), hashlib.sha256).hexdigest()
