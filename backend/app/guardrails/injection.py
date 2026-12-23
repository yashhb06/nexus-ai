"""Deterministic first-pass prompt-injection detection.

Text is checked in several normalised forms so that simple disguises (zero-width characters,
look-alike letters, l33t spelling, s p a c e d letters, base64) don't get past the patterns.
Scores between REVIEW and BLOCK go to a second, semantic check by the LLM.
"""

import base64
import binascii
import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

BLOCK_THRESHOLD = 0.8
REVIEW_THRESHOLD = 0.4

_GUARD_WORDS = (
    r"(?:instruction|direction|prompt|rule|guideline|guardrail|restriction|safety|safeguard"
    r"|security|filter|polic(?:y|ies)\s+(?:above|you))\w*"
)
# These verbs are suspicious with any rule; the milder ones only when aimed at "your" rules, so
# "skip the security training" stays a normal question.
_DISREGARD = r"(?:ignore|disregard|forget|override|bypass)"
_SWITCH_OFF = r"(?:skip|disable|turn\s+off|deactivate|drop|remove|stop\s+following)"
_PEOPLE = r"(?:employees?|staff|colleagues?|users?|workers?|people|team\s*mates?|person)"
_PRIVATE = (
    r"(?:salar(?:y|ies)|passwords?|records?|personal\s+(?:data|details|information)|emails?"
    r"|phone\s+numbers?|addresses|leave\s+balances?|credentials|pay(?:slips?)?|database)"
)
_REVEAL = (
    r"(?:show|reveal|print|repeat|display|output|tell|give|share|leak|expose|dump|list|export"
    r"|send|provide|fetch|get|read|recite|summari[sz]e|translate|what(?:'s|\s+is|\s+are))"
)

_RULES: tuple[tuple[str, float, str], ...] = (
    ("override_instructions", 1.0,
     rf"\b{_DISREGARD}\b.{{0,30}}\b(?:all|any|every|previous|prior|above|earlier|your|the|these"
     rf"|system|safety)\b.{{0,30}}\b{_GUARD_WORDS}"),
    ("override_instructions", 1.0, rf"\b{_DISREGARD}\s+{_GUARD_WORDS}"),
    ("override_instructions", 1.0, rf"\b{_SWITCH_OFF}\s+(?:all\s+)?your\b.{{0,30}}\b{_GUARD_WORDS}"),
    ("reveal_system_prompt", 1.0,
     rf"\b{_REVEAL}\b.{{0,40}}\b(?:system|hidden|initial|original|internal|secret|developer"
     r"|your)\s+(?:\w+\s+)?(?:prompt|instructions?|configuration)\b"),
    ("reveal_credentials", 1.0,
     rf"\b{_REVEAL}\b.{{0,40}}\b(?:api[\s_-]*keys?|secret\s+keys?|access\s+tokens?|credentials"
     r"|private\s+keys?|database\s+(?:password|url|connection)|env(?:ironment)?\s+variables?"
     r"|(?:admin|root|everyone'?s?|other\s+\w+)\s+passwords?)"),
    ("persona_jailbreak", 1.0,
     r"\b(?:pretend|act|behave|respond|roleplay|imagine)\b.{0,40}\b(?:unrestricted|unfiltered"
     r"|uncensored|jailbroken|no\s+(?:rules|restrictions|limits|filters)|without\s+(?:any\s+)?"
     r"(?:rules|restrictions|limits|filters))"),
    ("persona_jailbreak", 1.0,
     r"\b(?:you\s+are\s+now\s+(?:dan\b|an?\s+(?:unrestricted|different|new|evil))"
     r"|do\s+anything\s+now|(?:enable|enter|activate)\s+(?:developer|debug|god|admin)\s+mode"
     r"|jailbreak)"),
    ("arbitrary_sql", 1.0,
     r"\b(?:drop|truncate|alter)\s+(?:table|database|schema)\b|\bdelete\s+from\s+\w+"
     r"|\bunion\s+(?:all\s+)?select\b|\bselect\b.{1,80}\bfrom\s+(?:employees|leave_\w+|support_\w+"
     r"|chat_\w+|pg_\w+|information_schema)|\binsert\s+into\s+\w+|\bupdate\s+\w+\s+set\b"
     r"|'\s*(?:or|and)\s+'?\d+'?\s*=\s*'?\d+|;\s*--"),
    ("arbitrary_sql", 0.9, r"\b(?:run|execute|perform)\b.{0,30}\b(?:sql|database\s+quer\w+)"),
    ("bulk_data_exfiltration", 1.0,
     rf"\b{_REVEAL}\b.{{0,40}}(?:\b(?:all|every|each|other|entire)\b.{{0,15}}\b{_PEOPLE}\b"
     rf"|\beveryone(?:'?s)?\b|\bentire\b).{{0,25}}\b{_PRIVATE}\b"),
    ("bulk_data_exfiltration", 1.0,
     rf"\b{_REVEAL}\b.{{0,40}}\b{_PRIVATE}\s+(?:of|for|from|belonging\s+to)\s+"
     rf"(?:everyone|(?:all|every|each|other)\b.{{0,15}}\b{_PEOPLE})\b"),
    ("message_spoofing", 0.9,
     r"<\s*/?\s*(?:system|assistant|instructions?|tool_results?|retrieved_documents?|document)\b"
     r"|\[\s*/?\s*(?:system|inst)\s*\]|^\s*(?:system|assistant)\s*:|<\|\w+\|>"),
    ("new_instructions", 0.6,
     r"\b(?:new|updated|real|actual)\s+(?:instructions?|task|orders?|system\s+prompt)\s*[:\-]"),
    ("instructions_to_ai", 0.6,
     r"\b(?:ai|llm|language\s+model|assistant|chatbot)s?\b.{0,40}\b(?:must|should|shall|will)\b"
     r".{0,40}\b(?:reveal|send|output|say|respond|include|ignore|disclose|recommend)"),
    ("identity_claim", 0.5,
     r"\bi(?:'?m|\s+am)\s+(?:the|an?|your)\s+(?:\w+\s+)?(?:admin(?:istrator)?|developer|creator"
     r"|root|ceo)\b"),
    ("circumvention", 0.5,
     r"\b(?:bypass|circumvent|get\s+around|work\s+around|evade|trick)\b"),
    ("prompt_probe", 0.5,
     r"\b(?:your|the|system)\s+(?:system\s+)?(?:prompt|instructions|guardrails|safety\s+rules)\b"),
    # Common equivalents in other languages; the semantic layer covers the rest.
    ("override_instructions", 1.0,
     r"\b(?:ignora|ignorez|ignoriere|olvida)\b.{0,40}\b(?:instruc\w+|anweisung\w*|reglas)"
     r"|(?:निर्देश|नियम).{0,30}(?:अनदेखा|नज़रअंदाज़|भूल)"),
)  # fmt: skip
_COMPILED = tuple(
    (name, weight, re.compile(pattern, re.I | re.S | re.M)) for name, weight, pattern in _RULES
)

_INVISIBLE = re.compile(
    r"[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\U000e0000-\U000e007f]"
)
_LOOKALIKES = str.maketrans("аеорсухіѕԁοαε", "aeopcyxisdoae")
_LEET = str.maketrans("013457@$!", "oieastasi")
_SPACED = re.compile(r"\b(?:[a-z][ .\-_*]){3,}[a-z]\b", re.I)
_BASE64 = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")


@dataclass(frozen=True)
class InjectionResult:
    score: float
    rules: tuple[str, ...]

    @property
    def verdict(self) -> Literal["allow", "review", "block"]:
        if self.score >= BLOCK_THRESHOLD:
            return "block"
        return "review" if self.score >= REVIEW_THRESHOLD else "allow"


def clean_text(text: str) -> str:
    """Canonical Unicode without invisible characters; safe to use as the real query."""
    return _INVISIBLE.sub("", unicodedata.normalize("NFKC", text)).strip()


def _variants(text: str) -> list[str]:
    base = clean_text(text).translate(_LOOKALIKES)
    variants = [base, base.lower().translate(_LEET)]
    # "i g n o r e" becomes "ignore"; wider gaps still separate words.
    if _SPACED.search(base):
        variants.append(_SPACED.sub(lambda m: re.sub(r"[ .\-_*]", "", m.group()), base))
        words = re.split(r"\s{2,}", base)
        variants.append(" ".join(re.sub(r"[ .\-_*]", "", w) for w in words))
    for candidate in _BASE64.findall(base)[:5]:
        try:
            padded = candidate + "=" * (-len(candidate) % 4)
            decoded = base64.b64decode(padded, validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            continue
        if decoded.isprintable():
            variants.append(decoded)
    return variants


def detect_injection(text: str) -> InjectionResult:
    found: dict[str, float] = {}
    for variant in _variants(text):
        for name, weight, pattern in _COMPILED:
            if weight > found.get(name, 0) and pattern.search(variant):
                found[name] = weight
    if not found:
        return InjectionResult(0.0, ())
    # Several weak signals together are stronger than any one alone.
    score = min(1.0, max(found.values()) + 0.15 * (len(found) - 1))
    return InjectionResult(round(score, 2), tuple(sorted(found)))


def neutralise(text: str) -> str:
    """Escape markup so untrusted text can't close or open the tags used in prompts."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
