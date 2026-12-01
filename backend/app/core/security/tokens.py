import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

import jwt

from app.core.clock import utcnow
from app.core.errors import AuthenticationError

ACCESS_TOKEN_TYPE = "access"


@dataclass(frozen=True)
class AccessClaims:
    user_id: str
    token_version: int
    expires_at: datetime


@dataclass(frozen=True)
class IssuedAccessToken:
    token: str
    expires_in_seconds: int


class AccessTokenCodec:
    def __init__(
        self, secret: str, algorithm: str, issuer: str, audience: str, ttl_minutes: int
    ) -> None:
        self._secret = secret
        self._algorithm = algorithm
        self._issuer = issuer
        self._audience = audience
        self._ttl = timedelta(minutes=ttl_minutes)

    def issue(self, user_id: str, token_version: int) -> IssuedAccessToken:
        now = utcnow()
        payload = {
            "sub": user_id,
            "ver": token_version,
            "typ": ACCESS_TOKEN_TYPE,
            "iat": now,
            "nbf": now,
            "exp": now + self._ttl,
            "iss": self._issuer,
            "aud": self._audience,
            "jti": uuid.uuid4().hex,
        }
        token = jwt.encode(payload, self._secret, algorithm=self._algorithm)
        return IssuedAccessToken(token=token, expires_in_seconds=int(self._ttl.total_seconds()))

    def decode(self, token: str) -> AccessClaims:
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[self._algorithm],
                issuer=self._issuer,
                audience=self._audience,
                options={"require": ["sub", "exp", "iat", "ver", "typ"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationError("Access token expired", code="token_expired") from exc
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Invalid access token", code="invalid_token") from exc
        if payload.get("typ") != ACCESS_TOKEN_TYPE:
            raise AuthenticationError("Invalid access token", code="invalid_token")
        return AccessClaims(
            user_id=str(payload["sub"]),
            token_version=int(payload["ver"]),
            expires_at=datetime.fromtimestamp(payload["exp"], tz=utcnow().tzinfo),
        )


def generate_opaque_token(num_bytes: int) -> str:
    return secrets.token_urlsafe(num_bytes)


def hash_opaque_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
