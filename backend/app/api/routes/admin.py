"""Read-only observability for administrators (role checked on every request)."""

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.dependencies import AdminDep, ServicesDep
from app.db.models import AuditLog, SecurityEvent
from app.schemas.api import AuditLogResponse, SecurityEventResponse

router = APIRouter(prefix="/admin", tags=["Administration"])
Limit = Annotated[int, Query(ge=1, le=200)]


@router.get("/security-events")
def security_events(
    _: AdminDep, services: ServicesDep, limit: Limit = 50
) -> list[SecurityEventResponse]:
    with services.database.session() as session:
        rows = session.scalars(
            select(SecurityEvent).order_by(SecurityEvent.id.desc()).limit(limit)
        ).all()
        return [SecurityEventResponse.model_validate(row) for row in rows]


@router.get("/audit-logs")
def audit_logs(_: AdminDep, services: ServicesDep, limit: Limit = 50) -> list[AuditLogResponse]:
    with services.database.session() as session:
        rows = session.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()
        return [AuditLogResponse.model_validate(row) for row in rows]
