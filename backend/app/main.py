"""FastAPI application factory and composition root."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.agent.graph import build_graph
from app.agent.nodes import AgentNodes
from app.api.dependencies import Services
from app.api.middleware import RequestContextMiddleware
from app.api.rate_limit import RateLimiter
from app.api.routes import admin, auth, chat, employee, health, knowledge, tickets
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging, log_event, request_id_var
from app.db.session import Database, build_engine
from app.rag.embeddings import EmbeddingProvider, build_embedding_provider
from app.rag.retrieval import Retriever
from app.schemas.api import ErrorBody, ErrorResponse
from app.services.chat_service import ChatService
from app.services.employee_service import EmployeeService
from app.services.knowledge_service import KnowledgeService
from app.services.llm_service import LLMProvider, build_llm_provider
from app.services.mcp_client import MCPGateway
from app.services.security_events import SecurityEventRecorder
from app.services.ticket_service import TicketService

logger = logging.getLogger("nexus.app")


def _error(status: int, code: str, message: str, details: list | None = None) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(
            code=code, message=message, request_id=request_id_var.get(), details=details
        )
    )
    return JSONResponse(body.model_dump(exclude_none=True), status_code=status)


def _register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError) -> JSONResponse:
        return _error(exc.status_code, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Omit the submitted value: it may be a password or personal data.
        details = [
            {"field": ".".join(str(p) for p in e["loc"][1:]), "problem": e["msg"]}
            for e in exc.errors()
        ]
        return _error(422, "invalid_request", "Some fields are not valid.", details)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
        return _error(exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(SQLAlchemyError)
    async def database_error(_: Request, exc: SQLAlchemyError) -> JSONResponse:
        log_event(logger, "database_error", logging.ERROR, error=type(exc).__name__)
        return _error(
            503, "database_unavailable", "The service is temporarily unavailable. Please try again."
        )

    @app.exception_handler(Exception)
    async def unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled_error", exc_info=exc)
        return _error(500, AppError.code, AppError.message)


def create_app(
    settings: Settings | None = None,
    *,
    llm: LLMProvider | None = None,
    embedder: EmbeddingProvider | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging()

    database = Database(
        build_engine(
            settings.database_url,
            pool_size=settings.db_pool_size,
            statement_timeout_ms=settings.db_statement_timeout_ms,
        )
    )
    llm = llm or build_llm_provider(settings)
    embedder = embedder or build_embedding_provider(settings)
    retriever = Retriever(
        embedder,
        top_k=settings.retrieval_top_k,
        min_similarity=settings.retrieval_min_similarity,
        min_coverage=settings.retrieval_min_coverage,
    )
    mcp = MCPGateway(settings)
    events = SecurityEventRecorder(database)
    ticket_service = TicketService(mcp)
    graph = build_graph(
        AgentNodes(settings, database, llm, embedder, retriever, mcp, ticket_service, events)
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if llm.is_mock:
            log_event(logger, "mock_llm_active", logging.WARNING, note="Answers are not from an AI")
        # Load the embedding model now rather than during someone's first question.
        await asyncio.to_thread(embedder.embed_query, "warm up")
        log_event(logger, "started", llm=llm.name, embeddings=embedder.name)
        yield
        database.dispose()

    app = FastAPI(
        title="NEXUS AI API",
        version="1.0.0",
        description="Enterprise HR and IT helpdesk assistant (demonstration project).",
        lifespan=lifespan,
        docs_url=None if settings.environment == "production" else "/docs",
        redoc_url=None,
        openapi_url=None if settings.environment == "production" else "/openapi.json",
        responses={
            code: {"model": ErrorResponse, "description": text}
            for code, text in ((401, "Not signed in"), (429, "Rate limited"), (503, "Unavailable"))
        },
    )
    app.state.services = Services(
        settings=settings,
        database=database,
        chat=ChatService(settings, database, graph, llm),
        employees=EmployeeService(mcp),
        tickets=ticket_service,
        knowledge=KnowledgeService(database, embedder),
        events=events,
        limiter=RateLimiter(),
    )
    _register_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware, max_body_bytes=settings.max_body_bytes)

    api = APIRouter(prefix="/api/v1")
    for module in (auth, chat, employee, tickets, knowledge, admin):
        api.include_router(module.router)
    app.include_router(api)
    app.include_router(health.router)
    return app
