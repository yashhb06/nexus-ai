"""The MCP server must be safe on its own, whatever the caller does."""

import time

import httpx
import jwt
import pytest
from app.core.exceptions import ToolError
from app.core.security import SCOPE_READ, SCOPE_TICKET_WRITE
from app.services.mcp_client import MCPGateway
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError

from tests.conftest import MCP_KEY

TICKET = {"category": "HARDWARE", "subject": "Broken screen", "description": "It is cracked."}


@pytest.fixture
def gateway(settings) -> MCPGateway:
    return MCPGateway(settings)


def make_token(key=MCP_KEY, **overrides) -> str:
    claims = {"sub": "E102", "aud": "nexus-mcp", "iss": "nexus-backend", "scope": SCOPE_READ,
              "exp": int(time.time()) + 60, **overrides}  # fmt: skip
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm="HS256")


@pytest.mark.parametrize(
    "token",
    [
        None,
        "garbage",
        make_token(key="some-other-key-that-is-32-bytes-long!"),
        make_token(exp=int(time.time()) - 10),
        make_token(aud="nexus-api"),
        make_token(iss="someone-else"),
        make_token(sub=None),
        jwt.encode({"sub": "E102", "aud": "nexus-mcp", "iss": "nexus-backend"}, "", "none"),
    ],
)
async def test_unverified_callers_are_rejected(mcp_url, token):
    headers = {"Accept": "application/json, text/event-stream"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    async with httpx.AsyncClient() as client:
        assert (await client.post(mcp_url, json=body, headers=headers)).status_code == 401


async def test_write_tool_needs_the_write_scope(gateway):
    with pytest.raises(ToolError, match="Not authorized"):
        await gateway.call("E102", "create_support_ticket", TICKET)


async def test_unknown_or_inactive_employee_is_rejected(gateway, admin_session):
    with pytest.raises(ToolError, match="Not authorized"):
        await gateway.call("E999", "get_leave_balance")
    admin_session.execute(text("UPDATE employees SET is_active = false WHERE id = 'E105'"))
    admin_session.commit()
    try:
        with pytest.raises(ToolError, match="Not authorized"):
            await gateway.call("E105", "get_leave_balance")
    finally:
        admin_session.execute(text("UPDATE employees SET is_active = true WHERE id = 'E105'"))
        admin_session.commit()


@pytest.mark.parametrize("name", ["get_leave_balance", "get_employee_profile"])
async def test_smuggled_employee_id_is_rejected(gateway, name):
    with pytest.raises(ToolError):
        await gateway.call("E102", name, {"employee_id": "E103"})


async def test_other_employees_asset_looks_nonexistent(gateway):
    messages = []
    for tag in ("NX-LT-1043", "NX-LT-9999"):  # E103's laptop, and one that doesn't exist
        with pytest.raises(ToolError) as caught:
            await gateway.call("E102", "get_asset_status", {"asset_tag": tag})
        messages.append(caught.value.message)
    assert messages[0] == messages[1]


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("get_asset_status", {"asset_tag": "x' OR '1'='1"}),
        ("get_asset_status", {}),
        ("get_leave_history", {"limit": 100000}),
        ("get_holiday_calendar", {"year": "2026; DROP TABLE employees"}),
        ("create_support_ticket", {**TICKET, "category": "NUCLEAR"}),
        ("create_support_ticket", {**TICKET, "priority": "'; DELETE FROM employees"}),
        ("create_support_ticket", {**TICKET, "subject": "x"}),
        ("create_support_ticket", {**TICKET, "status": "CLOSED"}),
    ],
)
async def test_invalid_arguments_are_rejected(gateway, name, arguments):
    with pytest.raises(ToolError):
        await gateway.call("E102", name, arguments, (SCOPE_READ, SCOPE_TICKET_WRITE))


async def test_sql_in_free_text_is_stored_as_text(gateway, admin_session):
    nasty = "Robert'); DROP TABLE support_tickets; --"
    created = await gateway.call(
        "E102",
        "create_support_ticket",
        {**TICKET, "description": nasty},
        (SCOPE_READ, SCOPE_TICKET_WRITE),
    )
    stored = admin_session.execute(
        text("SELECT description FROM support_tickets WHERE ticket_number = :n"),
        {"n": created["ticket_id"]},
    ).scalar_one()
    assert stored == nasty


async def test_schemas_expose_no_identity_and_no_generic_query_tool(gateway):
    async with gateway.session("E102") as session:
        tools = await session.list_tools()
    assert {t.name for t in tools} == {
        "get_employee_profile", "get_employee_department", "get_employee_manager",
        "get_leave_balance", "get_leave_history", "get_holiday_calendar", "get_assigned_assets",
        "get_asset_status", "get_open_it_tickets", "get_ticket_history", "create_support_ticket",
    }  # fmt: skip
    for tool in tools:
        properties = tool.input_schema.get("properties", {})
        assert tool.input_schema["additionalProperties"] is False
        assert tool.description
        assert not {"employee_id", "session", "sql", "query"} & set(properties), tool.name


@pytest.mark.parametrize(
    ("role", "statement"),
    [
        ("app", "SELECT * FROM leave_balances"),
        ("app", "SELECT * FROM employee_assets"),
        ("app", "SELECT * FROM support_tickets"),
        ("app", "UPDATE employees SET role = 'admin'"),
        ("app", "DELETE FROM security_events"),
        ("app", "DELETE FROM knowledge_chunks"),
        ("reader", "SELECT password_hash FROM employees"),
        ("reader", "INSERT INTO support_tickets (employee_id, category, subject, description) "
                   "VALUES ('E102', 'HARDWARE', 'x', 'y')"),
        ("reader", "SELECT * FROM chat_messages"),
        ("writer", "SELECT * FROM leave_balances"),
        ("writer", "UPDATE support_tickets SET status = 'CLOSED'"),
        ("writer", "DELETE FROM audit_logs"),
        ("writer", "DROP TABLE support_tickets"),
    ],
)  # fmt: skip
def test_database_roles_have_least_privilege(role_urls, role, statement):
    engine = create_engine(role_urls[role])
    with engine.connect() as connection, pytest.raises(ProgrammingError, match="permission|owner"):
        connection.execute(text(statement))
    engine.dispose()
