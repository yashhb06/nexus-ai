"""The rule-based stand-in must tell "open a ticket" from "my open tickets"."""

import pytest
from app.services.llm_mock import MockLLMProvider


@pytest.mark.parametrize(
    "question",
    [
        "Show my open tickets",
        "Do I have any open tickets?",
        "What is the status of my open ticket about the VPN?",
        "List my open IT tickets",
    ],
)
async def test_existing_tickets_are_looked_up(question):
    llm = MockLLMProvider()
    assert (await llm.analyze(question, [], None)).intent == "EMPLOYEE_INFORMATION"


@pytest.mark.parametrize(
    "question",
    [
        "Open a ticket: my monitor flickers",
        "Please open a new IT support ticket",
        "Open ticket for VPN problem",
        "Can you open another ticket?",
        "Create a ticket: my keyboard is broken",
        "Help me create an IT support ticket.",
    ],
)
async def test_new_tickets_are_drafted(question):
    llm = MockLLMProvider()
    assert (await llm.analyze(question, [], None)).intent == "CREATE_TICKET"
