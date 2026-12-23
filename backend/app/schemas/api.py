"""Request and response bodies of the REST API."""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.rag.citations import Citation
from app.schemas.agent import Intent, Outcome, TicketCategory, TicketDraft, TicketPriority


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str | None = None
    details: list[dict[str, Any]] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


# --- Authentication ---


class LoginRequest(StrictModel):
    employee_id: Annotated[
        str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[Ee]\d{3,6}$")
    ]
    password: str = Field(min_length=1, max_length=128)


class CurrentUser(BaseModel):
    employee_id: str
    full_name: str
    role: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: CurrentUser


# --- Chat ---


class ChatRequest(StrictModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: UUID | None = None
    # For analytics only. Voice and text take exactly the same path.
    channel: Literal["text", "voice"] = "text"


class ToolActivity(BaseModel):
    name: str
    status: Literal["success", "error"]
    duration_ms: int


class ChatResponse(BaseModel):
    message_id: int
    conversation_id: UUID
    answer: str
    intent: Intent
    outcome: Outcome
    citations: list[Citation]
    tool_calls: list[ToolActivity]
    ticket_draft: TicketDraft | None = None
    ticket_id: str | None = None
    ticket_offered: bool = False
    pii_redacted: list[str] = []
    provider: str
    is_mock: bool
    created_at: datetime


class ChatHistoryMessage(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    intent: str | None
    outcome: str | None
    citations: list[Citation]
    tool_calls: list[ToolActivity]
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    conversation_id: UUID | None
    messages: list[ChatHistoryMessage]
    # Lets a reloaded page show the Confirm/Cancel or Yes/No buttons again.
    pending_stage: Literal["offered", "collecting", "awaiting_confirmation"] | None = None


class DeletedResponse(BaseModel):
    deleted: int


# --- Employee (shapes match the MCP tool outputs) ---


class DepartmentResponse(BaseModel):
    code: str
    name: str
    location: str


class ManagerResponse(BaseModel):
    has_manager: bool
    full_name: str | None = None
    job_title: str | None = None
    email: str | None = None


class EmployeeResponse(BaseModel):
    employee_id: str
    full_name: str
    email: str
    job_title: str
    department: str
    location: str
    hire_date: date
    role: str
    manager: ManagerResponse


class LeaveTypeResponse(BaseModel):
    leave_type: str
    entitled: float
    used: float
    remaining: float


class LeaveBalanceResponse(BaseModel):
    year: int
    annual_leave_remaining: float
    sick_leave_remaining: float
    casual_leave_remaining: float
    total_leave_remaining: float
    breakdown: list[LeaveTypeResponse]


class LeaveRecordResponse(BaseModel):
    leave_type: str
    start_date: date
    end_date: date
    days: float
    status: str


class HolidayResponse(BaseModel):
    date: date
    weekday: str
    name: str
    optional: bool


class LeaveOverviewResponse(BaseModel):
    balance: LeaveBalanceResponse
    history: list[LeaveRecordResponse]
    holidays: list[HolidayResponse]


class AssetResponse(BaseModel):
    asset_tag: str
    asset_type: str
    model: str
    status: str
    assigned_on: date
    warranty_until: date


class AssetListResponse(BaseModel):
    count: int
    assets: list[AssetResponse]


# --- Tickets ---


class CreateTicketRequest(StrictModel):
    category: TicketCategory
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=160)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=4000)
    ]
    priority: TicketPriority = "MEDIUM"
    confirmed: bool = Field(False, description="Must be true: the user has reviewed the ticket")


class CreatedTicketResponse(BaseModel):
    ticket_id: str
    status: str
    created_at: datetime


class TicketResponse(BaseModel):
    ticket_id: str
    category: str
    subject: str
    description: str
    priority: str
    status: str
    created_at: datetime
    updated_at: datetime


class TicketListResponse(BaseModel):
    count: int
    tickets: list[TicketResponse]


# --- Knowledge base ---


class KnowledgeDocumentResponse(BaseModel):
    id: int
    title: str
    department: Literal["HR", "IT"]
    category: str
    source_filename: str
    version: str
    effective_date: date
    chunk_count: int
    status: Literal["indexed", "needs_reindex"]
    updated_at: datetime


class KnowledgeListResponse(BaseModel):
    count: int
    documents: list[KnowledgeDocumentResponse]


class KnowledgeHealthResponse(BaseModel):
    status: Literal["ok", "empty", "needs_reindex"]
    documents: int
    chunks: int
    embedding_provider: str
    is_mock: bool


# --- Administration ---


class SecurityEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    severity: str
    employee_id: str | None
    request_id: str | None
    details: dict[str, Any]
    created_at: datetime


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: str | None
    action: str
    outcome: str
    duration_ms: int | None
    request_id: str | None
    created_at: datetime
