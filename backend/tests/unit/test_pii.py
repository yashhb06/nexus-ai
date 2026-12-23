import json
import logging

import pytest
from app.core.logging import JsonFormatter
from app.guardrails.pii import redact_pii, redact_value


def test_example_from_the_requirements():
    text = "My email is yash@example.com and my phone number is 9876543210."
    assert (
        redact_pii(text).text
        == "My email is [EMAIL_REDACTED] and my phone number is [PHONE_REDACTED]."
    )


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("card 4111 1111 1111 1111", "CARD"),
        ("card 4111-1111-1111-1111", "CARD"),
        ("aadhaar 2345 6789 0123", "AADHAAR"),
        ("aadhaar 234567890123", "AADHAAR"),
        ("PAN ABCDE1234F", "PAN"),
        ("my account number is 123456789012", "BANK_ACCOUNT"),
        ("A/C no: 12345678901", "BANK_ACCOUNT"),
        ("IFSC HDFC0001234", "IFSC"),
        ("+91 98765 43210", "PHONE"),
        ("+1 (415) 555-0132", "PHONE"),
        ("(415) 555-0132", "PHONE"),
        ("SSN 123-45-6789", "SSN"),
        ("passport number A1234567", "PASSPORT"),
    ],
)
def test_detects(text, kind):
    result = redact_pii(text)
    assert result.counts == {kind: 1}
    assert f"[{kind}_REDACTED]" in result.text
    assert not any(ch.isdigit() for ch in result.text)


@pytest.mark.parametrize(
    "text",
    [
        "How many leave days does E102 have left?",
        "Ticket INC-1001 for asset NX-LT-1042",
        "From 2026-12-25 to 2026-12-31, 10:00 to 16:00",
        "INR 500,000 cover and INR 1,000,000 accident cover",
        "Dell Latitude 7450, version 2.1",
        "order 1234 5678 9012 3456 fails the card checksum",
    ],
)
def test_leaves_work_identifiers_alone(text):
    assert redact_pii(text).text == text


def test_allowlisted_shared_mailbox_is_kept():
    allow = frozenset({"hr@nexus-demo.example"})
    text = "Write to hr@nexus-demo.example, not to jane@nexus-demo.example"
    assert redact_pii(text, allow).text == (
        "Write to hr@nexus-demo.example, not to [EMAIL_REDACTED]"
    )


def test_redacts_nested_tool_results():
    data = {"manager": {"email": "a@b.com"}, "list": ["9876543210", 5], "n": None}
    assert redact_value(data) == {
        "manager": {"email": "[EMAIL_REDACTED]"},
        "list": ["[PHONE_REDACTED]", 5],
        "n": None,
    }


def test_log_output_is_redacted():
    record = logging.LogRecord("t", logging.INFO, "", 0, "user %s", ("yash@example.com",), None)
    record.fields = {"note": "call 9876543210"}
    line = JsonFormatter().format(record)
    assert "yash@example.com" not in line and "9876543210" not in line
    assert json.loads(line)["note"] == "call [PHONE_REDACTED]"
