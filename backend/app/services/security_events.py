"""Security events and audit records: metadata only, never message text."""

import asyncio
import logging
from typing import Any, Literal
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError

from app.core.logging import log_event, request_id_var
from app.db.models import AuditLog, SecurityEvent
from app.db.session import Database

logger = logging.getLogger("nexus.security")


class SecurityEventRecorder:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def record(
        self,
        event_type: str,
        severity: Literal["low", "medium", "high"],
        *,
        employee_id: str | None = None,
        conversation_id: UUID | None = None,
        **details: Any,
    ) -> None:
        log_event(
            logger, "security_event", logging.WARNING, type=event_type, severity=severity, **details
        )
        event = SecurityEvent(
            event_type=event_type,
            severity=severity,
            employee_id=employee_id,
            conversation_id=conversation_id,
            request_id=request_id_var.get(),
            details=details,
        )
        await asyncio.to_thread(self._save, event)

    async def audit(
        self, action: str, outcome: str, employee_id: str | None, duration_ms: int | None = None
    ) -> None:
        entry = AuditLog(
            action=action,
            outcome=outcome,
            employee_id=employee_id,
            duration_ms=duration_ms,
            request_id=request_id_var.get(),
        )
        await asyncio.to_thread(self._save, entry)

    def _save(self, row: SecurityEvent | AuditLog) -> None:
        # The log line above is already written; a database outage must not undo a block.
        try:
            with self._database.session() as session:
                session.add(row)
        except SQLAlchemyError as exc:
            log_event(logger, "event_write_failed", logging.ERROR, error=type(exc).__name__)
