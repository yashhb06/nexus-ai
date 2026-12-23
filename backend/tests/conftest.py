"""Shared fixtures: real PostgreSQL, a real MCP server over HTTP, mock LLM and embeddings.

Each pytest process creates and drops its own database, so suites can run in parallel. Set
TEST_ADMIN_DATABASE_URL to use an existing PostgreSQL server instead of the embedded one.
"""

import os
import socket
import sys
import threading
import time
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
import uvicorn
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
for entry in (ROOT, ROOT / "backend", ROOT / "scripts"):
    sys.path.insert(0, str(entry))

from app.api.dependencies import SESSION_COOKIE  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.main import create_app  # noqa: E402
from app.rag.embeddings import HashEmbeddingProvider  # noqa: E402
from app.rag.ingestion import Ingestor  # noqa: E402
from bootstrap_database import BootstrapSettings, bootstrap  # noqa: E402
from seed_database import seed  # noqa: E402

from mcp_server.config import MCPSettings  # noqa: E402
from mcp_server.server import create_app as create_mcp_app  # noqa: E402

PASSWORD = "test-password-123"
SECRET_KEY = "test-secret-key-for-access-tokens-0001"
MCP_KEY = "test-signing-key-for-mcp-identity-0002"


@pytest.fixture(scope="session")
def admin_url() -> Iterator[str]:
    base = os.environ.get("TEST_ADMIN_DATABASE_URL")
    if not base:
        import embedded_postgres

        base = embedded_postgres.start(ROOT / ".dev-data" / "test-postgres")
    name = f"nexus_test_{os.getpid()}"
    server = create_engine(base, isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    yield make_url(base).set(database=name).render_as_string(hide_password=False)
    with server.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"))
        # Roles belong to the whole server, so each run has its own and removes them.
        for role in ("app", "reader", "writer"):
            connection.execute(text(f"DROP ROLE IF EXISTS nexus_test_{role}_{os.getpid()}"))
    server.dispose()


@pytest.fixture(scope="session")
def role_urls(admin_url: str) -> dict[str, str]:
    """Migrated, seeded and ingested database, reached through the least-privilege roles."""

    def url(role: str) -> str:
        parsed = make_url(admin_url).set(username=role, password=f"{role}-test")
        return parsed.render_as_string(hide_password=False)

    urls = {
        "app": url(f"nexus_test_app_{os.getpid()}"),
        "reader": url(f"nexus_test_reader_{os.getpid()}"),
        "writer": url(f"nexus_test_writer_{os.getpid()}"),
    }
    bootstrap(
        BootstrapSettings(
            admin_database_url=admin_url,
            database_url=urls["app"],
            mcp_database_url=urls["reader"],
            mcp_write_database_url=urls["writer"],
        )
    )
    engine = create_engine(admin_url)
    with Session(engine) as session, session.begin():
        seed(session, PASSWORD)
        report = Ingestor(HashEmbeddingProvider(), 700, 100).ingest_directory(
            session, ROOT / "knowledge_base"
        )
        assert not report.failed
    engine.dispose()
    return urls


@pytest.fixture
def admin_session(admin_url: str, role_urls: dict[str, str]) -> Iterator[Session]:
    """Owner access, for arranging data and checking what was really stored."""
    engine = create_engine(admin_url)
    with Session(engine) as session:
        yield session
    engine.dispose()


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def mcp_url(role_urls: dict[str, str]) -> Iterator[str]:
    port = _free_port()
    app = create_mcp_app(
        MCPSettings(
            mcp_database_url=role_urls["reader"],
            mcp_write_database_url=role_urls["writer"],
            mcp_signing_key=MCP_KEY,
            mcp_port=port,
        )
    )
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started:
        if time.monotonic() > deadline or not thread.is_alive():
            raise RuntimeError("MCP server did not start")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/mcp"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture
def settings(role_urls: dict[str, str], mcp_url: str) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        database_url=role_urls["app"],
        secret_key=SECRET_KEY,
        mcp_signing_key=MCP_KEY,
        mcp_server_url=mcp_url,
        llm_provider="mock",
        embedding_provider="hash",
        chat_rate_limit_per_minute=1000,
        api_rate_limit_per_minute=10_000,
        login_rate_limit_per_minute=1000,
    )


@pytest_asyncio.fixture
async def make_client(settings: Settings) -> AsyncIterator:
    """Factory for API clients; pass overrides to change settings or providers."""
    opened: list = []

    async def make(login: str | None = "E102", app_settings: Settings | None = None, **providers):
        app = create_app(app_settings or settings, **providers)
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://test",
        )
        opened.append((client, app))
        if login:
            # The login endpoint has its own tests; hashing a password here would slow every test.
            token = create_access_token(login, app_settings or settings)
            client.cookies.set(SESSION_COOKIE, token)
        return client

    yield make
    for client, app in opened:
        await client.aclose()
        app.state.services.database.dispose()


@pytest_asyncio.fixture
async def client(make_client) -> httpx.AsyncClient:
    return await make_client()


@pytest.fixture
def ask():
    """Send a chat message and return the response body."""

    async def send(client: httpx.AsyncClient, message: str, conversation_id: str | None = None):
        body = {"message": message, "conversation_id": conversation_id}
        response = await client.post("/api/v1/chat", json=body)
        assert response.status_code == 200, response.text
        return response.json()

    return send
