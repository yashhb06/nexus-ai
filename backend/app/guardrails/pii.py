"""Deterministic PII detection and redaction.

Patterns run in order, most specific first, so a card number is never half-matched as a
phone number. Internal identifiers (E102, INC-1001, NX-LT-1042), dates and amounts don't
match any pattern.
"""

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


def _luhn_valid(value: str) -> bool:
    digits = [int(c) for c in value if c.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, digit in enumerate(reversed(digits)):
        if i % 2:
            digit = digit * 2 - 9 if digit > 4 else digit * 2
        total += digit
    return total % 10 == 0


@dataclass(frozen=True)
class _Pattern:
    kind: str
    regex: re.Pattern[str]
    valid: Callable[[str], bool] = lambda _: True
    group: int = 0  # redact only this group, keeping surrounding words


_I = re.IGNORECASE
_PATTERNS = (
    _Pattern("EMAIL", re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")),
    _Pattern("CARD", re.compile(r"(?<![\w-])\d(?:[ -]?\d){12,18}(?![\w-])"), _luhn_valid),
    _Pattern(
        "BANK_ACCOUNT",
        re.compile(
            r"\b(?:bank\s+)?(?:account|acct|a/c)(?:\s*(?:number|num|no\.?|#))?"
            r"\s*(?:is|:|=|-)?\s*(\d(?:[ -]?\d){8,17})(?!\w)",
            _I,
        ),
        group=1,
    ),
    _Pattern(
        "AADHAAR", re.compile(r"(?<![\w-])(?<!\d )[2-9]\d{3}([ -]?)\d{4}\1\d{4}(?![\w-]| \d)")
    ),
    _Pattern("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", _I)),
    _Pattern("IFSC", re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")),
    _Pattern("SSN", re.compile(r"(?<![\w-])\d{3}-\d{2}-\d{4}(?![\w-])")),
    _Pattern(
        "PASSPORT",
        re.compile(
            r"\bpassport(?:\s*(?:number|no\.?|#))?\s*(?:is|:|=)?\s*([A-Z]{1,2}\d{6,8})\b", _I
        ),
        group=1,
    ),
    _Pattern(
        "PHONE",
        re.compile(
            r"(?<![\w-])(?:"
            r"\+\d{1,3}[ .-]?(?:\(?\d{2,5}\)?[ .-]?){2,4}\d{0,4}\d"  # international
            r"|(?:0|91[ -]?)?[6-9]\d{4}[ -]?\d{5}"  # Indian mobile
            r"|\(\d{3}\)\s?\d{3}[ .-]?\d{4}|\d{3}[.-]\d{3}[.-]\d{4}"  # North American
            r")(?![\w-])"
        ),
    ),
)


@dataclass
class RedactionResult:
    text: str
    counts: Counter[str] = field(default_factory=Counter)

    @property
    def found(self) -> bool:
        return bool(self.counts)


def redact_pii(text: str, allowlist: frozenset[str] = frozenset()) -> RedactionResult:
    """Replace personal identifiers with [KIND_REDACTED]; report kinds, never values."""
    counts: Counter[str] = Counter()

    for pattern in _PATTERNS:

        def replace(match: re.Match[str], pattern: _Pattern = pattern) -> str:
            value = match.group(pattern.group)
            if value.lower() in allowlist or not pattern.valid(value):
                return match.group(0)
            counts[pattern.kind] += 1
            start, end = match.span(pattern.group)
            offset = match.start()
            whole = match.group(0)
            token = f"[{pattern.kind}_REDACTED]"
            return whole[: start - offset] + token + whole[end - offset :]

        text = pattern.regex.sub(replace, text)
    return RedactionResult(text, counts)


def redact_value(value: Any, allowlist: frozenset[str] = frozenset()) -> Any:
    """Redact every string inside JSON-like data (tool results)."""
    if isinstance(value, str):
        return redact_pii(value, allowlist).text
    if isinstance(value, dict):
        return {k: redact_value(v, allowlist) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_value(v, allowlist) for v in value]
    return value
