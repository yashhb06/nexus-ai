"""Outages must produce a clear message, not a crash or an invented answer."""

import asyncio

import pytest
from app.core.exceptions import LLMError, LLMTimeoutError
from app.services.llm_mock import MockLLMProvider

DEAD = "http://127.0.0.1:9/mcp"


async def test_llm_timeout_and_outage(make_client, ask):
    for error in (LLMTimeoutError(), LLMError()):

        class Down(MockLLMProvider):
            async def analyze(self, *args, error=error):
                raise error

        reply = await ask(await make_client(llm=Down()), "What is the leave policy?")
        assert reply["outcome"] == "error"
        assert reply["answer"] == error.message
        assert reply["citations"] == []


async def test_whole_agent_has_a_time_limit(make_client, settings, ask):
    class Slow(MockLLMProvider):
        async def analyze(self, *args):
            await asyncio.sleep(30)

    client = await make_client(
        llm=Slow(), app_settings=settings.model_copy(update={"agent_timeout_seconds": 0.3})
    )
    reply = await ask(client, "What is the leave policy?")
    assert reply["outcome"] == "error" and "too long" in reply["answer"]


async def test_mcp_outage(make_client, settings, ask):
    client = await make_client(app_settings=settings.model_copy(update={"mcp_server_url": DEAD}))
    reply = await ask(client, "How many leave days do I have left?")
    assert reply["outcome"] == "error" and "temporarily unavailable" in reply["answer"]
    # Policy questions don't need MCP and keep working.
    assert (await ask(client, "What is the leave policy?"))["outcome"] == "answered"
    response = await client.get("/api/v1/employee/leave")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "employee_service_unavailable"
    ready = await client.get("/ready")
    assert ready.status_code == 503 and ready.json()["database"] is True


async def test_ticket_can_be_retried_after_an_outage(make_client, settings, ask):
    working = await make_client()
    draft = await ask(working, "Create a ticket: my keyboard is broken")
    broken = await make_client(app_settings=settings.model_copy(update={"mcp_server_url": DEAD}))
    failed = await ask(broken, "Confirm", draft["conversation_id"])
    assert failed["outcome"] == "error" and failed["ticket_id"] is None
    retried = await ask(working, "Confirm", draft["conversation_id"])
    assert retried["outcome"] == "ticket_created"


async def test_database_outage(make_client, settings):
    url = "postgresql+psycopg://u:p@127.0.0.1:9/none"
    client = await make_client(
        login=None, app_settings=settings.model_copy(update={"database_url": url})
    )
    response = await client.post(
        "/api/v1/auth/login", json={"employee_id": "E102", "password": "x"}
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "127.0.0.1" not in response.text
    assert (await client.get("/ready")).status_code == 503
    assert (await client.get("/health")).status_code == 200


async def test_unexpected_error_hides_details(make_client):
    class Broken(MockLLMProvider):
        async def analyze(self, *args):
            raise RuntimeError("secret detail")

    client = await make_client(llm=Broken())
    response = await client.post("/api/v1/chat", json={"message": "leave policy?"})
    assert response.status_code == 500 and "secret detail" not in response.text
    streamed = await client.post("/api/v1/chat/stream", json={"message": "leave policy?"})
    assert '"type": "error"' in streamed.text and "secret detail" not in streamed.text


@pytest.mark.parametrize("message", ["   ", "\u200b"])
async def test_empty_message(client, ask, message):
    assert (await ask(client, message))["outcome"] == "error"
