"""Password hashing and JWT access tokens.

Passwords: hashed with scrypt from Python's standard library (hashlib).
  - scrypt is deliberately slow and memory-hungry, which makes guessing
    passwords from a stolen database expensive.
  - Each password gets its own random salt, so two players with the same
    password get different hashes.
  - The stored string records its own parameters ("scrypt$n$r$p$salt$hash"),
    so the cost can be raised later without breaking old hashes.

Tokens: signed JWTs (HS256) made with PyJWT. A token says "this is account X
with role Y until time Z" and is signed with the server's secret, so it can't
be forged or edited by the client.

These functions take the secret and lifetime as arguments instead of reading
settings themselves, which keeps them pure and easy to test.
"""
import base64
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt

# scrypt cost: n=2**14, r=8, p=1 uses ~16 MB and tens of milliseconds per hash.
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1
SALT_BYTES = 16
KEY_BYTES = 32
ALGORITHM = "HS256"


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def hash_password(password: str) -> str:
    salt = os.urandom(SALT_BYTES)
    key = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=KEY_BYTES)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(key)}"


def verify_password(password: str, stored: str) -> bool:
    """True if `password` matches the stored hash. Never raises on bad input."""
    try:
        scheme, n, r, p, salt_b64, key_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        salt, expected = base64.b64decode(salt_b64), base64.b64decode(key_b64)
        key = hashlib.scrypt(
            password.encode("utf-8"), salt=salt, n=int(n), r=int(r), p=int(p), dklen=len(expected)
        )
    except (ValueError, TypeError):
        return False
    # compare_digest takes the same time whether the first or last byte differs,
    # so response timing leaks nothing about the hash.
    return hmac.compare_digest(key, expected)


class TokenError(Exception):
    """The token is missing, expired, tampered with or malformed."""


def create_access_token(*, account_id: str, role: str, secret: str, minutes: int) -> str:
    now = datetime.now(timezone.utc)
    claims = {"sub": account_id, "role": role, "iat": now, "exp": now + timedelta(minutes=minutes)}
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def decode_access_token(token: str, *, secret: str) -> dict:
    try:
        # Passing algorithms explicitly blocks the classic "alg: none" attack.
        claims = jwt.decode(token, secret, algorithms=[ALGORITHM], options={"require": ["sub", "exp"]})
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Your session has expired. Log in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("Invalid token.") from exc
    return claims
