"""Ticket creation, shared by the chat workflow and the REST endpoint."""

from app.agent.tools import CREATE_TICKET_TOOL
from app.core.security import SCOPE_READ, SCOPE_TICKET_WRITE
from app.guardrails.pii import redact_pii
from app.schemas.agent import TicketDraft
from app.schemas.api import CreatedTicketResponse, TicketListResponse
from app.services.mcp_client import MCPGateway


class TicketService:
    def __init__(self, mcp: MCPGateway) -> None:
        self._mcp = mcp

    async def create_confirmed(self, employee_id: str, draft: TicketDraft) -> CreatedTicketResponse:
        """Call only after the employee has confirmed. This is the only place a write-scoped
        MCP token is issued."""
        result = await self._mcp.call(
            employee_id,
            CREATE_TICKET_TOOL,
            {
                "category": draft.category,
                "subject": redact_pii(draft.subject).text[:160],
                "description": redact_pii(draft.description).text[:4000],
                "priority": draft.priority,
            },
            scopes=(SCOPE_READ, SCOPE_TICKET_WRITE),
        )
        return CreatedTicketResponse.model_validate(result)

    async def list_all(self, employee_id: str) -> TicketListResponse:
        result = await self._mcp.call(employee_id, "get_ticket_history")
        return TicketListResponse.model_validate(result)
