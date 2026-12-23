"""Chat endpoints. Voice input is transcribed in the browser and sent here as ordinary text, so
there is no separate voice route that could skip a guardrail."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.dependencies import ServicesDep, UserDep
from app.core.exceptions import AppError
from app.schemas.api import ChatHistoryResponse, ChatRequest, ChatResponse, DeletedResponse

router = APIRouter(prefix="/chat", tags=["Chat"])
logger = logging.getLogger("nexus.api")


@router.post("")
async def send_message(body: ChatRequest, user: UserDep, services: ServicesDep) -> ChatResponse:
    services.limiter.check(f"chat:{user.employee_id}", services.settings.chat_rate_limit_per_minute)
    return await services.chat.respond(user.employee_id, body)


@router.post("/stream", response_class=StreamingResponse)
async def stream_message(
    body: ChatRequest, user: UserDep, services: ServicesDep
) -> StreamingResponse:
    """Server-sent events: `step` and `tool` progress, then one validated `message`."""
    services.limiter.check(f"chat:{user.employee_id}", services.settings.chat_rate_limit_per_minute)

    async def events() -> AsyncIterator[str]:
        try:
            async for event in services.chat.stream(user.employee_id, body):
                if event["type"] == "message":
                    event = {**event, "message": event["message"].model_dump(mode="json")}
                yield f"data: {json.dumps(event)}\n\n"
        except AppError as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': exc.message})}\n\n"
        except Exception:
            # Headers are already sent, so the error handler can't answer; tell the client here.
            logger.exception("stream_failed")
            yield f"data: {json.dumps({'type': 'error', 'message': AppError.message})}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


@router.get("/history")
async def get_history(
    user: UserDep, services: ServicesDep, conversation_id: UUID | None = None
) -> ChatHistoryResponse:
    return await asyncio.to_thread(services.chat.history, user.employee_id, conversation_id)


@router.delete("/history")
async def delete_history(
    user: UserDep, services: ServicesDep, conversation_id: UUID | None = None
) -> DeletedResponse:
    """Delete one conversation, or all of the employee's conversations."""
    deleted = await asyncio.to_thread(services.chat.clear, user.employee_id, conversation_id)
    return DeletedResponse(deleted=deleted)
