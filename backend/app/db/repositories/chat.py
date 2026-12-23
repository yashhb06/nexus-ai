from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.db.models import ChatConversation, ChatMessage


def get_or_create_conversation(
    session: Session, employee_id: str, conversation_id: UUID | None
) -> ChatConversation | None:
    """None when the ID doesn't exist or belongs to someone else."""
    if conversation_id is None:
        conversation = ChatConversation(employee_id=employee_id)
        session.add(conversation)
        session.flush()
        return conversation
    return session.scalar(
        select(ChatConversation).where(
            ChatConversation.id == conversation_id, ChatConversation.employee_id == employee_id
        )
    )


def latest_conversation(session: Session, employee_id: str) -> ChatConversation | None:
    return session.scalar(
        select(ChatConversation)
        .where(ChatConversation.employee_id == employee_id)
        .order_by(ChatConversation.updated_at.desc())
        .limit(1)
    )


def recent_messages(session: Session, conversation_id: UUID, limit: int) -> list[ChatMessage]:
    rows = session.scalars(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.id.desc())
        .limit(limit)
    ).all()
    return list(reversed(rows))


def delete_conversations(session: Session, employee_id: str, conversation_id: UUID | None) -> int:
    statement = delete(ChatConversation).where(ChatConversation.employee_id == employee_id)
    if conversation_id is not None:
        statement = statement.where(ChatConversation.id == conversation_id)
    return session.execute(statement).rowcount


def claim_pending_ticket(
    session: Session, conversation_id: UUID, employee_id: str, ttl_minutes: int
) -> dict[str, Any] | None:
    """Atomically take the draft awaiting confirmation, so two confirmations can't both use it."""
    conversation = session.scalar(
        select(ChatConversation)
        .where(ChatConversation.id == conversation_id, ChatConversation.employee_id == employee_id)
        .with_for_update()
    )
    pending = conversation.pending_action if conversation else None
    if not pending or pending.get("stage") != "awaiting_confirmation":
        return None
    created = datetime.fromisoformat(pending["created_at"])
    if created < datetime.now(UTC) - timedelta(minutes=ttl_minutes):
        return None
    conversation.pending_action = None
    return pending


def set_pending_ticket(
    session: Session, conversation_id: UUID, pending: dict[str, Any] | None
) -> None:
    session.execute(
        update(ChatConversation)
        .where(ChatConversation.id == conversation_id)
        .values(pending_action=pending, updated_at=datetime.now(UTC))
    )
