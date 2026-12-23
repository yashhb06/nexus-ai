"""Runs the agent for one message and stores the redacted exchange."""

import asyncio
import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from app.agent.state import AgentState
from app.core.config import Settings
from app.core.exceptions import LLMTimeoutError, NotFoundError
from app.core.logging import log_event
from app.db.models import ChatConversation, ChatMessage
from app.db.repositories import chat as repository
from app.db.session import Database
from app.guardrails.pii import redact_pii
from app.schemas.agent import HistoryMessage, PendingTicket
from app.schemas.api import (
    ChatHistoryMessage,
    ChatHistoryResponse,
    ChatRequest,
    ChatResponse,
    ToolActivity,
)
from app.services.llm_service import LLMProvider

logger = logging.getLogger("nexus.chat")

# Refused and failed turns are kept for the user to see but never fed back to the model.
_EXCLUDED_FROM_CONTEXT = ("blocked", "unauthorized", "out_of_scope", "error")


class ChatService:
    def __init__(
        self, settings: Settings, database: Database, graph: Any, llm: LLMProvider
    ) -> None:
        self._settings = settings
        self._database = database
        self._graph = graph
        self._llm = llm

    async def respond(self, employee_id: str, request: ChatRequest) -> ChatResponse:
        async for event in self.stream(employee_id, request):
            if event["type"] == "message":
                return event["message"]
        raise RuntimeError("The agent finished without a response")

    async def stream(self, employee_id: str, request: ChatRequest) -> AsyncIterator[dict[str, Any]]:
        """Yield progress events, then one validated `message` event.

        Answer text is never streamed as it is generated: it must pass output validation and
        redaction before anyone sees it.
        """
        state = await asyncio.to_thread(self._load, employee_id, request)
        log_event(logger, "chat_started", channel=request.channel, history=len(state["history"]))
        final: AgentState = state
        try:
            async with asyncio.timeout(self._settings.agent_timeout_seconds):
                async for mode, payload in self._graph.astream(
                    state, stream_mode=["custom", "values"]
                ):
                    if mode == "custom":
                        yield payload
                    else:
                        final = payload
        except TimeoutError:
            log_event(logger, "agent_timeout", logging.ERROR)
            final = {
                **state,
                "intent": final.get("intent", "UNANSWERABLE"),
                "outcome": "error",
                "error": LLMTimeoutError.code,
                "answer": LLMTimeoutError.message,
            }
        yield {"type": "message", "message": await asyncio.to_thread(self._save, state, final)}

    def _load(self, employee_id: str, request: ChatRequest) -> AgentState:
        with self._database.session() as session:
            conversation = repository.get_or_create_conversation(
                session, employee_id, request.conversation_id
            )
            if conversation is None:
                raise NotFoundError("Conversation not found.")
            rows = repository.recent_messages(
                session, conversation.id, self._settings.history_messages * 2
            )
            return {
                "query": request.message,
                "employee_id": employee_id,
                "conversation_id": conversation.id,
                "history": self._context(rows),
                "pending_ticket": self._pending(conversation),
            }

    def _context(self, rows: list[ChatMessage]) -> list[HistoryMessage]:
        kept: list[HistoryMessage] = []
        for index, row in enumerate(rows):
            reply = rows[index + 1] if row.role == "user" and index + 1 < len(rows) else row
            if reply.outcome not in _EXCLUDED_FROM_CONTEXT:
                kept.append(HistoryMessage(role=row.role, content=row.content[:1500]))
        return kept[-self._settings.history_messages :]

    def _pending(self, conversation: ChatConversation) -> PendingTicket | None:
        if not conversation.pending_action:
            return None
        pending = PendingTicket.model_validate(conversation.pending_action)
        ttl = timedelta(minutes=self._settings.pending_action_ttl_minutes)
        expired = datetime.fromisoformat(pending.created_at) < datetime.now(UTC) - ttl
        return None if expired else pending

    def _save(self, initial: AgentState, final: AgentState) -> ChatResponse:
        pending = final.get("pending_ticket")
        tools = [
            ToolActivity(
                name=r.name,
                status="error" if r.data is None else "success",
                duration_ms=r.duration_ms,
            )
            for r in final.get("tool_results", [])
        ]
        citations = final.get("citations", [])
        # Blocked messages stop before the redaction node, so redact again here.
        allowlist = self._settings.pii_allowlist_set
        question = redact_pii(final["query"], allowlist).text[: self._settings.max_input_chars]
        with self._database.session() as session:
            session.add(
                ChatMessage(
                    conversation_id=initial["conversation_id"], role="user", content=question
                )
            )
            session.flush()
            reply = ChatMessage(
                conversation_id=initial["conversation_id"],
                role="assistant",
                content=final["answer"],
                intent=final["intent"],
                outcome=final["outcome"],
                citations=[c.model_dump() for c in citations],
                tool_calls=[t.model_dump() for t in tools],
            )
            session.add(reply)
            repository.set_pending_ticket(
                session,
                initial["conversation_id"],
                pending.model_dump(mode="json") if pending else None,
            )
            session.flush()
            session.refresh(reply)
            return ChatResponse(
                message_id=reply.id,
                conversation_id=initial["conversation_id"],
                answer=final["answer"],
                intent=final["intent"],
                outcome=final["outcome"],
                citations=citations,
                tool_calls=tools,
                ticket_draft=final.get("ticket_draft"),
                ticket_id=final.get("ticket_id"),
                ticket_offered=bool(pending and pending.stage == "offered"),
                pii_redacted=final.get("security", {}).get("pii_types", []),
                provider=self._llm.name,
                is_mock=self._llm.is_mock,
                created_at=reply.created_at,
            )

    def history(self, employee_id: str, conversation_id: UUID | None) -> ChatHistoryResponse:
        """The given conversation, or the employee's most recent one."""
        with self._database.session() as session:
            if conversation_id is None:
                conversation = repository.latest_conversation(session, employee_id)
                if conversation is None:
                    return ChatHistoryResponse(conversation_id=None, messages=[])
            else:
                conversation = repository.get_or_create_conversation(
                    session, employee_id, conversation_id
                )
                if conversation is None:
                    raise NotFoundError("Conversation not found.")
            pending = self._pending(conversation)
            return ChatHistoryResponse(
                conversation_id=conversation.id,
                messages=[
                    ChatHistoryMessage.model_validate(row, from_attributes=True)
                    for row in repository.recent_messages(session, conversation.id, 100)
                ],
                pending_stage=pending.stage if pending else None,
            )

    def clear(self, employee_id: str, conversation_id: UUID | None) -> int:
        with self._database.session() as session:
            return repository.delete_conversations(session, employee_id, conversation_id)
