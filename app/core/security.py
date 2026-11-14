"""Password hashing and JWT tokens (infrastructure services)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt


class PasswordHasher:
    """PBKDF2-HMAC-SHA256 hasher. Format: ``pbkdf2_sha256$<iter>$<salt>$<hash>``."""

    algorithm = "pbkdf2_sha256"

    def __init__(self, iterations: int = 120_000) -> None:
        self.iterations = iterations

    def hash(self, password: str) -> str:
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, self.iterations)
        return "$".join(
            [self.algorithm, str(self.iterations), base64.b64encode(salt).decode(), base64.b64encode(digest).decode()]
        )

    def verify(self, password: str, encoded: str) -> bool:
        try:
            algorithm, iterations, salt_b64, hash_b64 = encoded.split("$")
        except ValueError:
            return False
        if algorithm != self.algorithm:
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt_b64), int(iterations))
        return hmac.compare_digest(digest, base64.b64decode(hash_b64))


class TokenService:
    """Issues and decodes JWT access tokens (``sub`` = user id)."""

    def __init__(self, secret: str, algorithm: str = "HS256", expire_minutes: int = 60) -> None:
        self.secret = secret
        self.algorithm = algorithm
        self.expire_minutes = expire_minutes

    def create(self, user_id: int, role: str) -> str:
        now = datetime.now(timezone.utc)
        payload = {"sub": str(user_id), "role": role, "iat": now, "exp": now + timedelta(minutes=self.expire_minutes)}
        return jwt.encode(payload, self.secret, algorithm=self.algorithm)

    def decode_user_id(self, token: str) -> int | None:
        try:
            payload = jwt.decode(token, self.secret, algorithms=[self.algorithm])
            return int(payload["sub"])
        except (jwt.PyJWTError, KeyError, ValueError):
            return None
