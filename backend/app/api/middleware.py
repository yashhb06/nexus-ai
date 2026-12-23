"""Pure ASGI middleware, so server-sent events are not buffered."""

import json
import logging
import re
import time
from uuid import uuid4

from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import log_event, request_id_var

logger = logging.getLogger("nexus.http")
_SAFE_REQUEST_ID = re.compile(r"^[\w-]{8,64}$")


class RequestContextMiddleware:
    """Request ID, access log, security headers and a request body limit."""

    def __init__(self, app: ASGIApp, max_body_bytes: int) -> None:
        self._app = app
        self._max_body = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        supplied = headers.get(b"x-request-id", b"").decode("latin-1")
        declared = headers.get(b"content-length", b"").decode("latin-1")
        request_id = supplied if _SAFE_REQUEST_ID.match(supplied) else uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status = 500
        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self._max_body:  # no Content-Length, or a false one
                raise HTTPException(413, "The request is too large.")
            return message

        async def send_with_headers(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [
                    *message.get("headers", []),
                    (b"x-request-id", request_id.encode()),
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                ]
            await send(message)

        try:
            if declared.isdigit() and int(declared) > self._max_body:
                await self._reject(send_with_headers, request_id)
            else:
                await self._app(scope, limited_receive, send_with_headers)
        finally:
            log_event(
                logger,
                "http_request",
                method=scope["method"],
                path=scope["path"],
                status=status,
                duration_ms=round((time.perf_counter() - started) * 1000),
            )
            request_id_var.reset(token)

    @staticmethod
    async def _reject(send: Send, request_id: str) -> None:
        body = json.dumps(
            {
                "error": {
                    "code": "request_too_large",
                    "message": "The request is too large.",
                    "request_id": request_id,
                }
            }
        ).encode()
        headers = [(b"content-type", b"application/json"), (b"connection", b"close")]
        await send({"type": "http.response.start", "status": 413, "headers": headers})
        await send({"type": "http.response.body", "body": body})
