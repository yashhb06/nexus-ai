"""NEXUS AI MCP server: allowlisted, typed tools over PostgreSQL.

There is no generic query tool. Each tool runs a fixed SQLAlchemy statement filtered by the
employee ID in the caller's verified token.
"""

import functools
import inspect
import json
import logging
import time
from collections.abc import Callable
from typing import Any

import uvicorn
from app.db.models import AuditLog
from app.db.session import Database, build_engine
from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.tools.base import Tool
from mcp.server.transport_security import TransportSecuritySettings
from mcp_types import ToolAnnotations
from pydantic import AnyHttpUrl
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse

from mcp_server.config import MCPSettings, get_mcp_settings
from mcp_server.security.authorization import (
    SCOPE_READ,
    SCOPE_TICKET_WRITE,
    SignedIdentityVerifier,
    authorize,
    current_identity,
)
from mcp_server.tools import employee_tools, leave_tools, ticket_tools

logger = logging.getLogger("nexus.mcp")

READ_TOOLS: tuple[Callable[..., Any], ...] = (
    employee_tools.get_employee_profile,
    employee_tools.get_employee_department,
    employee_tools.get_employee_manager,
    employee_tools.get_assigned_assets,
    employee_tools.get_asset_status,
    leave_tools.get_leave_balance,
    leave_tools.get_leave_history,
    leave_tools.get_holiday_calendar,
    ticket_tools.get_open_it_tickets,
    ticket_tools.get_ticket_history,
)
WRITE_TOOLS: tuple[Callable[..., Any], ...] = (ticket_tools.create_support_ticket,)


def _log(event: str, level: int = logging.INFO, **fields: Any) -> None:
    logger.log(level, json.dumps({"logger": "nexus.mcp", "event": event, **fields}))


class ToolRegistry:
    """Wraps tool functions with identity, authorization, auditing and safe errors."""

    def __init__(self, reader: Database, writer: Database) -> None:
        self._reader = reader
        self._writer = writer

    def build(self) -> list[Tool]:
        return [self._tool(fn, self._reader, SCOPE_READ) for fn in READ_TOOLS] + [
            self._tool(fn, self._writer, SCOPE_TICKET_WRITE) for fn in WRITE_TOOLS
        ]

    def _tool(self, fn: Callable[..., Any], database: Database, scope: str) -> Tool:
        signature = inspect.signature(fn)
        # `session` and `employee_id` are supplied here and never appear in the schema.
        public = list(signature.parameters.values())[2:]

        @functools.wraps(fn)
        def run(**arguments: Any) -> Any:
            started = time.perf_counter()
            identity = current_identity()
            outcome = "error"
            try:
                with database.session() as session:
                    authorize(session, identity, scope)
                    result = fn(session, identity.employee_id, **arguments)
                outcome = "success"
                return result
            except ToolError:
                outcome = "rejected"
                raise
            except SQLAlchemyError as exc:
                _log("database_error", logging.ERROR, tool=fn.__name__, error=type(exc).__name__)
                raise ToolError("The employee database is temporarily unavailable.") from exc
            finally:
                duration = round((time.perf_counter() - started) * 1000)
                self._audit(fn.__name__, identity.employee_id, outcome, duration)

        run.__signature__ = signature.replace(parameters=public)  # type: ignore[attr-defined]
        run.__annotations__ = {
            **{p.name: p.annotation for p in public},
            "return": signature.return_annotation,
        }
        is_read = scope == SCOPE_READ
        tool = Tool.from_function(
            run,
            description=inspect.cleandoc(fn.__doc__ or "").replace("\n", " "),
            annotations=ToolAnnotations(
                read_only_hint=is_read, destructive_hint=False, idempotent_hint=is_read
            ),
        )
        # Reject unknown arguments (such as a smuggled employee_id) instead of ignoring them.
        model = tool.fn_metadata.arg_model
        model.model_config["extra"] = "forbid"
        model.model_rebuild(force=True)
        tool.parameters["additionalProperties"] = False
        return tool

    def _audit(self, tool: str, employee_id: str, outcome: str, duration_ms: int) -> None:
        """Record that a tool ran. Arguments and results are never stored."""
        _log("tool_call", tool=tool, outcome=outcome, duration_ms=duration_ms)
        try:
            with self._writer.session() as session:
                session.add(
                    AuditLog(
                        employee_id=employee_id,
                        action=f"mcp.{tool}",
                        outcome=outcome,
                        duration_ms=duration_ms,
                    )
                )
        except SQLAlchemyError as exc:
            _log("audit_write_failed", logging.ERROR, tool=tool, error=type(exc).__name__)


def create_app(settings: MCPSettings) -> Starlette:
    reader = Database(build_engine(settings.mcp_database_url))
    writer = Database(build_engine(settings.mcp_write_database_url, pool_size=3))
    base_url = f"http://{settings.mcp_host}:{settings.mcp_port}"

    server = MCPServer(
        name="nexus-employee-services",
        version="1.0.0",
        instructions="Employee self-service data. All tools act on the signed-in employee only.",
        tools=ToolRegistry(reader, writer).build(),
        token_verifier=SignedIdentityVerifier(settings.mcp_signing_key),
        auth=AuthSettings(
            issuer_url=AnyHttpUrl(base_url),
            resource_server_url=AnyHttpUrl(f"{base_url}/mcp"),
            validate_token_resource=False,  # SignedIdentityVerifier checks the audience
        ),
    )

    @server.custom_route("/health", methods=["GET"])
    def health(_: Request) -> JSONResponse:
        try:
            with reader.session() as session:
                session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return JSONResponse({"status": "unavailable"}, status_code=503)
        return JSONResponse({"status": "ok"})

    allowed_hosts = [h.strip() for h in settings.mcp_allowed_hosts.split(",") if h.strip()]
    return server.streamable_http_app(
        json_response=True,
        stateless_http=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True, allowed_hosts=allowed_hosts
        ),
        host=settings.mcp_host,
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    for noisy in ("mcp", "uvicorn.access"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    settings = get_mcp_settings()
    uvicorn.run(create_app(settings), host=settings.mcp_host, port=settings.mcp_port)


if __name__ == "__main__":
    main()
