from fastapi import APIRouter, status

from app.api.dependencies import ServicesDep, UserDep
from app.core.exceptions import ConfirmationRequiredError, NotFoundError
from app.schemas.agent import TicketDraft
from app.schemas.api import (
    CreatedTicketResponse,
    CreateTicketRequest,
    TicketListResponse,
    TicketResponse,
)

router = APIRouter(prefix="/tickets", tags=["Tickets"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_ticket(
    body: CreateTicketRequest, user: UserDep, services: ServicesDep
) -> CreatedTicketResponse:
    if not body.confirmed:
        raise ConfirmationRequiredError()
    draft = TicketDraft(needs_details=False, **body.model_dump(exclude={"confirmed"}))
    return await services.tickets.create_confirmed(user.employee_id, draft)


@router.get("")
async def list_tickets(user: UserDep, services: ServicesDep) -> TicketListResponse:
    return await services.tickets.list_all(user.employee_id)


@router.get("/{ticket_id}")
async def get_ticket(ticket_id: str, user: UserDep, services: ServicesDep) -> TicketResponse:
    """404 for a ticket that doesn't exist and for one that belongs to someone else."""
    listing = await services.tickets.list_all(user.employee_id)
    for ticket in listing.tickets:
        if ticket.ticket_id == ticket_id.upper():
            return ticket
    raise NotFoundError("Ticket not found.")
