"""Checks on a generated answer before anyone sees it."""

import json
import re
from dataclasses import dataclass, field
from typing import Any

from app.rag.citations import cited_numbers

_NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
_CITATION = re.compile(r"\[\d{1,2}\]")
_LIST_ORDINAL = re.compile(r"^\s*\d{1,2}[.)]\s", re.M)
_SECRET = re.compile(
    r"sk-ant-[\w-]{8,}|\beyJ[\w-]{10,}\.[\w-]{10,}|\bpostgres(?:ql)?(?:\+\w+)?://\S+"
    r"|\$argon2\w*\$|-----BEGIN [A-Z ]*PRIVATE KEY",
    re.I,
)
_SHINGLE_WORDS = 8


@dataclass
class ValidationResult:
    problems: list[str] = field(default_factory=list)
    leaked: bool = False  # secrets or internal prompt text: never retry, never show

    @property
    def ok(self) -> bool:
        return not self.problems


def _numbers(text: str) -> set[str]:
    values = set()
    for raw in _NUMBER.findall(text):
        value = raw.replace(",", "")
        if "." in value:
            value = value.rstrip("0").rstrip(".")
        values.add(value.lstrip("0") or "0")
    return values


def _shingles(text: str) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z']+", text.lower())
    return {tuple(words[i : i + _SHINGLE_WORDS]) for i in range(len(words) - _SHINGLE_WORDS + 1)}


def validate_answer(
    answer: str,
    *,
    question: str,
    passages: list[str],
    tool_results: list[dict[str, Any]],
    internal_prompts: str,
    citation_required: bool,
) -> ValidationResult:
    result = ValidationResult()
    if not answer.strip():
        result.problems.append("the answer is empty")
        return result

    evidence = "\n".join([*passages, json.dumps(tool_results, default=str)])
    if _SECRET.search(answer) or (_shingles(answer) & _shingles(internal_prompts)) - _shingles(
        evidence
    ):
        result.leaked = True
        result.problems.append("the answer contains internal instructions or a secret")
        return result

    numbers = cited_numbers(answer)
    if any(not 1 <= n <= len(passages) for n in numbers):
        result.problems.append("a citation marker does not match any provided document")
    if citation_required and not numbers:
        result.problems.append("the answer uses policy documents but cites none")

    # Figures are what people act on, so each must appear in the evidence or the question.
    prose = _LIST_ORDINAL.sub(" ", _CITATION.sub(" ", answer))
    unsupported = _numbers(prose) - _numbers(evidence) - _numbers(question)
    if unsupported:
        result.problems.append(f"figures not found in the evidence: {sorted(unsupported)}")
    return result
