"""State carried through the LangGraph workflow for one message."""

from typing import Any, TypedDict
from uuid import UUID

from app.rag.citations import Citation
from app.rag.retrieval import RetrievedChunk
from app.schemas.agent import (
    HistoryMessage,
    Intent,
    Outcome,
    PendingTicket,
    QueryAnalysis,
    TicketDraft,
    ToolResult,
)


class SecurityEvaluation(TypedDict):
    verdict: str
    score: float
    rules: list[str]
    pii_types: list[str]


class AgentState(TypedDict, total=False):
    # Identity and input. employee_id comes from the verified session, never from the message.
    query: str  # PII-redacted from the pii_input node onward
    employee_id: str
    conversation_id: UUID
    history: list[HistoryMessage]

    security: SecurityEvaluation
    analysis: QueryAnalysis
    intent: Intent

    documents: list[RetrievedChunk]
    tool_results: list[ToolResult]

    pending_ticket: PendingTicket | None
    ticket_draft: TicketDraft | None  # shown to the user for confirmation this turn
    ticket_id: str | None
    offer_ticket: bool

    answer: str
    citations: list[Citation]
    outcome: Outcome  # once set, the request is decided and later stages are skipped
    error: str | None
    steps: list[dict[str, Any]]  # execution trace: node and duration
