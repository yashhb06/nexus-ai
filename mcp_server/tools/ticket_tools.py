"""Support ticket tools. create_support_ticket is the only write in this server."""

from typing import Annotated, Literal

from app.db.models import SupportTicket
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

Category = Literal[
    "HARDWARE",
    "NETWORK",
    "SOFTWARE",
    "ACCOUNT_ACCESS",
    "GENERAL_IT",
    "PAYROLL",
    "LEAVE",
    "GENERAL_HR",
]
Priority = Literal["LOW", "MEDIUM", "HIGH", "URGENT"]
IT_CATEGORIES = ("HARDWARE", "NETWORK", "SOFTWARE", "ACCOUNT_ACCESS", "GENERAL_IT")


class Ticket(BaseModel):
    ticket_id: str
    category: str
    subject: str
    description: str
    priority: str
    status: str
    created_at: str
    updated_at: str


class TicketList(BaseModel):
    count: int
    tickets: list[Ticket]


class CreatedTicket(BaseModel):
    ticket_id: str
    status: str
    created_at: str


def _ticket(row: SupportTicket) -> Ticket:
    return Ticket(
        ticket_id=row.ticket_number,
        category=row.category,
        subject=row.subject,
        description=row.description,
        priority=row.priority,
        status=row.status,
        created_at=row.created_at.isoformat(),
        updated_at=row.updated_at.isoformat(),
    )


def get_open_it_tickets(session: Session, employee_id: str) -> TicketList:
    """List the signed-in employee's IT tickets that are open or in progress."""
    rows = session.scalars(
        select(SupportTicket)
        .where(
            SupportTicket.employee_id == employee_id,
            SupportTicket.status.in_(("OPEN", "IN_PROGRESS")),
            SupportTicket.category.in_(IT_CATEGORIES),
        )
        .order_by(SupportTicket.id.desc())
        .limit(50)
    ).all()
    return TicketList(count=len(rows), tickets=[_ticket(r) for r in rows])


def get_ticket_history(session: Session, employee_id: str) -> TicketList:
    """List all of the signed-in employee's HR and IT tickets in any status, newest first."""
    rows = session.scalars(
        select(SupportTicket)
        .where(SupportTicket.employee_id == employee_id)
        .order_by(SupportTicket.id.desc())
        .limit(100)
    ).all()
    return TicketList(count=len(rows), tickets=[_ticket(r) for r in rows])


def create_support_ticket(
    session: Session,
    employee_id: str,
    category: Category,
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=160)],
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=4000)
    ],
    priority: Priority = "MEDIUM",
) -> CreatedTicket:
    """Create an HR or IT support ticket for the signed-in employee. Requires a token with the
    tickets:write scope, which the backend issues only after explicit user confirmation."""
    row = SupportTicket(
        employee_id=employee_id,
        category=category,
        subject=subject,
        description=description,
        priority=priority,
    )
    session.add(row)
    session.flush()
    return CreatedTicket(
        ticket_id=row.ticket_number, status=row.status, created_at=row.created_at.isoformat()
    )
