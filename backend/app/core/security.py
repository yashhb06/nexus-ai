"""Password hashing, access tokens, and the short-lived identity tokens sent to MCP."""

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import Settings
from app.core.exceptions import AuthenticationError

ALGORITHM = "HS256"
API_AUDIENCE = "nexus-api"
MCP_AUDIENCE = "nexus-mcp"
ISSUER = "nexus-backend"
MCP_TOKEN_TTL_SECONDS = 60

SCOPE_READ = "employee:read"
SCOPE_TICKET_WRITE = "tickets:write"

_hasher = PasswordHasher()
# Verified when the employee doesn't exist, so response time doesn't reveal valid IDs.
_DUMMY_HASH = _hasher.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


def _encode(settings_key: str, subject: str, audience: str, ttl: timedelta, **claims) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {"sub": subject, "aud": audience, "iss": ISSUER, "iat": now, "exp": now + ttl, **claims},
        settings_key,
        algorithm=ALGORITHM,
    )


def create_access_token(employee_id: str, settings: Settings) -> str:
    ttl = timedelta(minutes=settings.access_token_expire_minutes)
    return _encode(settings.secret_key, employee_id, API_AUDIENCE, ttl)


def decode_access_token(token: str, settings: Settings) -> str:
    try:
        claims = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITHM],
            audience=API_AUDIENCE,
            issuer=ISSUER,
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Your session has expired. Please sign in again.") from exc
    return claims["sub"]


def create_mcp_token(employee_id: str, scopes: tuple[str, ...], settings: Settings) -> str:
    """Identity assertion for the MCP server. Signed with a key the LLM never sees."""
    ttl = timedelta(seconds=MCP_TOKEN_TTL_SECONDS)
    return _encode(settings.mcp_signing_key, employee_id, MCP_AUDIENCE, ttl, scope=" ".join(scopes))
