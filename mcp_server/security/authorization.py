"""Authorization enforced inside the MCP server, independently of the agent.

The acting employee comes only from a signed, 60-second token minted by the backend for an
authenticated session. No tool accepts an employee ID, so an LLM or user cannot name one.
"""

from dataclasses import dataclass

import jwt
from app.db.models import Employee
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy import select
from sqlalchemy.orm import Session

SCOPE_READ = "employee:read"
SCOPE_TICKET_WRITE = "tickets:write"
AUDIENCE = "nexus-mcp"
ISSUER = "nexus-backend"


class SignedIdentityVerifier:
    """Implements the MCP SDK's TokenVerifier protocol."""

    def __init__(self, signing_key: str) -> None:
        self._key = signing_key

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            claims = jwt.decode(
                token,
                self._key,
                algorithms=["HS256"],
                audience=AUDIENCE,
                issuer=ISSUER,
                options={"require": ["exp", "sub", "aud", "iss"]},
            )
        except jwt.PyJWTError:
            return None
        return AccessToken(
            token=token,
            client_id=ISSUER,
            scopes=str(claims.get("scope", "")).split(),
            expires_at=claims["exp"],
            subject=claims["sub"],
        )


@dataclass(frozen=True)
class Identity:
    employee_id: str
    scopes: frozenset[str]


def current_identity() -> Identity:
    token = get_access_token()
    if token is None or not token.subject:
        raise ToolError("Not authenticated.")
    return Identity(token.subject, frozenset(token.scopes))


def authorize(session: Session, identity: Identity, required_scope: str) -> None:
    if required_scope not in identity.scopes:
        raise ToolError("Not authorized for this operation.")
    active = session.scalar(select(Employee.is_active).where(Employee.id == identity.employee_id))
    if not active:
        raise ToolError("Not authorized for this operation.")
