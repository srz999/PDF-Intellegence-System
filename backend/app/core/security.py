"""
Password hashing and JWT helpers.

Passwords are hashed with bcrypt (via passlib) — plaintext passwords are
never stored or logged. Sessions are stateless JSON Web Tokens signed with
JWT_SECRET (HS256).
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings

settings = get_settings()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: str, extra_claims: Optional[dict[str, Any]] = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    payload: dict[str, Any] = {"sub": subject, "exp": expire}
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[dict[str, Any]]:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        return None


def generate_reset_token() -> tuple[str, str]:
    """Returns (raw_token, hashed_token) for the password-reset flow. The raw
    token is put in the emailed link and never stored; only its hash is
    saved on the user row, so it works the same way a password does — a DB
    read alone can't be used to reset someone's password."""
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hash_reset_token(raw_token)


def hash_reset_token(raw_token: str) -> str:
    # A fast hash (not bcrypt) is fine here: unlike a user-chosen password,
    # this token is 256 bits of secrets.token_urlsafe randomness, so it
    # isn't brute-forceable regardless of hash speed.
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
