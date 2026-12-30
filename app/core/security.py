import hashlib
import hmac
import secrets
import time

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from app.core.config import get_settings

_hasher = PasswordHasher()  # Argon2id
DUMMY_HASH = _hasher.hash("timing-equaliser")

def hash_password(password: str) -> str:
    return _hasher.hash(password)

def verify_password(hashed: str, password: str) -> bool:
    try:
        return _hasher.verify(hashed, password)
    except VerificationError:
        return False

def create_access_token(user_id: int, version: int) -> str:
    s, now = get_settings(), int(time.time())
    claims = {"sub": str(user_id), "ver": version, "iat": now, "exp": now + s.access_ttl,
              "iss": s.app_name, "aud": s.app_name}
    return jwt.encode(claims, s.jwt_secret.get_secret_value(), algorithm="HS256")

def read_access_token(token: str) -> tuple[int, int]:
    s = get_settings()
    claims = jwt.decode(token, s.jwt_secret.get_secret_value(), algorithms=["HS256"],
                        issuer=s.app_name, audience=s.app_name,
                        options={"require": ["sub", "ver", "exp", "iat", "iss", "aud"]})
    return int(claims["sub"]), int(claims["ver"])

def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)

def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

def webhook_secret(nonce: str) -> str:
    """Derived, so the database alone cannot sign a webhook."""
    key = get_settings().webhook_key.get_secret_value()
    return hmac.new(key.encode(), nonce.encode(), "sha256").hexdigest()
