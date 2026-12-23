from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select

from app.api.rate_limit import RateLimiter
from app.core.config import Settings
from app.core.exceptions import AuthenticationError, PermissionDeniedError
from app.core.security import decode_access_token
from app.db.models import Employee
from app.db.session import Database
from app.schemas.api import CurrentUser
from app.services.chat_service import ChatService
from app.services.employee_service import EmployeeService
from app.services.knowledge_service import KnowledgeService
from app.services.security_events import SecurityEventRecorder
from app.services.ticket_service import TicketService

SESSION_COOKIE = "nexus_session"


@dataclass(frozen=True)
class Services:
    """Everything the routes need, built once at startup."""

    settings: Settings
    database: Database
    chat: ChatService
    employees: EmployeeService
    tickets: TicketService
    knowledge: KnowledgeService
    events: SecurityEventRecorder
    limiter: RateLimiter


def get_services(request: Request) -> Services:
    return request.app.state.services


ServicesDep = Annotated[Services, Depends(get_services)]


def get_current_user(request: Request, services: ServicesDep) -> CurrentUser:
    """Identify the employee from a Bearer token or the HttpOnly session cookie.

    The account is re-read on every request, so deactivation takes effect immediately.
    """
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer":
        token = request.cookies.get(SESSION_COOKIE, "")
    if not token:
        raise AuthenticationError()
    employee_id = decode_access_token(token, services.settings)
    with services.database.session() as session:
        row = session.execute(
            select(Employee.id, Employee.full_name, Employee.role).where(
                Employee.id == employee_id, Employee.is_active
            )
        ).one_or_none()
    if row is None:
        raise AuthenticationError()
    services.limiter.check(f"api:{employee_id}", services.settings.api_rate_limit_per_minute)
    return CurrentUser(employee_id=row.id, full_name=row.full_name, role=row.role)


UserDep = Annotated[CurrentUser, Depends(get_current_user)]


def require_admin(user: UserDep) -> CurrentUser:
    if user.role != "admin":
        raise PermissionDeniedError()
    return user


AdminDep = Annotated[CurrentUser, Depends(require_admin)]
