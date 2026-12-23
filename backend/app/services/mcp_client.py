"""Backend side of the MCP connection (streamable HTTP)."""

import logging
import time
from collections.abc import AsyncIterator, Generator
from contextlib import asynccontextmanager
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError

from app.core.config import Settings
from app.core.exceptions import ToolError, ToolUnavailableError
from app.core.logging import log_event
from app.core.security import SCOPE_READ, create_mcp_token
from app.schemas.agent import ToolSpec

logger = logging.getLogger("nexus.mcp_client")


class _IdentityAuth(httpx2.Auth):
    """Signs each HTTP request with a fresh 60-second token for the acting employee."""

    def __init__(self, employee_id: str, scopes: tuple[str, ...], settings: Settings) -> None:
        self._args = (employee_id, scopes, settings)

    def auth_flow(
        self, request: httpx2.Request
    ) -> Generator[httpx2.Request, httpx2.Response, None]:
        request.headers["Authorization"] = f"Bearer {create_mcp_token(*self._args)}"
        yield request


class MCPSession:
    def __init__(self, client: Client) -> None:
        self._client = client

    async def list_tools(self) -> list[ToolSpec]:
        try:
            listed = await self._client.list_tools()
        except (MCPError, httpx2.HTTPError) as exc:
            raise ToolUnavailableError() from exc
        return [
            ToolSpec(name=t.name, description=t.description or "", input_schema=t.input_schema)
            for t in listed.tools
        ]

    async def call(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Run a tool. Raises ToolError if it rejects the call, ToolUnavailableError if down."""
        started = time.perf_counter()
        outcome = "unavailable"
        try:
            result = await self._client.call_tool(name, arguments or {})
            outcome = "error" if result.is_error else "success"
        except (MCPError, httpx2.HTTPError) as exc:
            raise ToolUnavailableError() from exc
        finally:
            log_event(
                logger,
                "mcp_call",
                tool=name,
                outcome=outcome,
                duration_ms=round((time.perf_counter() - started) * 1000),
            )
        if result.is_error:
            text = " ".join(getattr(block, "text", "") for block in result.content)
            message = text.removeprefix(f"Error executing tool {name}:").strip()
            if "temporarily unavailable" in message:
                raise ToolUnavailableError()
            raise ToolError(message or "The request could not be completed.")
        if not isinstance(result.structured_content, dict):
            raise ToolUnavailableError("Employee services returned an unexpected response.")
        return result.structured_content


class MCPGateway:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @asynccontextmanager
    async def session(
        self, employee_id: str, scopes: tuple[str, ...] = (SCOPE_READ,)
    ) -> AsyncIterator[MCPSession]:
        timeout = self._settings.mcp_timeout_seconds
        http_client = httpx2.AsyncClient(
            auth=_IdentityAuth(employee_id, scopes, self._settings),
            timeout=httpx2.Timeout(timeout, connect=5),
        )
        body_error: BaseException | None = None
        try:
            async with (
                http_client,
                Client(
                    streamable_http_client(self._settings.mcp_server_url, http_client=http_client),
                    read_timeout_seconds=timeout,
                ) as client,
            ):
                try:
                    yield MCPSession(client)
                except BaseException as exc:
                    body_error = exc
                    raise
        except BaseException as exc:
            # Task groups inside the SDK may wrap errors; surface the caller's own unchanged.
            if body_error is not None:
                raise body_error from None
            if isinstance(exc, Exception):
                log_event(logger, "mcp_connect_failed", logging.ERROR, error=type(exc).__name__)
                raise ToolUnavailableError() from exc
            raise

    async def call(
        self,
        employee_id: str,
        name: str,
        arguments: dict[str, Any] | None = None,
        scopes: tuple[str, ...] = (SCOPE_READ,),
    ) -> dict[str, Any]:
        async with self.session(employee_id, scopes) as session:
            return await session.call(name, arguments)
