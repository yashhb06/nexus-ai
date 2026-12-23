"""Section-aware chunking.

A policy section is the natural unit of meaning, so each becomes one chunk. Sections longer
than the limit are split on sentence boundaries, with overlap between the pieces.
"""

import math
import re
from dataclasses import dataclass

_HEADING = re.compile(r"^(?:#{1,6}\s+)?(\d+(?:\.\d+)*\.?\s+[A-Z][^.!?]{2,90})$|^#{1,6}\s+(.+)$")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class TextLine:
    text: str
    page: int | None = None


@dataclass(frozen=True)
class Chunk:
    index: int
    content: str
    section: str | None
    page: int | None
    token_count: int


def estimate_tokens(text: str) -> int:
    """Approximate token count (about 0.75 words per token), avoiding a tokenizer dependency."""
    return math.ceil(len(text.split()) / 0.75)


def _heading(line: str) -> str | None:
    match = _HEADING.match(line.strip())
    return (match.group(1) or match.group(2)).strip() if match else None


def chunk_lines(lines: list[TextLine], max_tokens: int, overlap_tokens: int) -> list[Chunk]:
    sections: list[tuple[str | None, list[TextLine]]] = [(None, [])]
    for line in lines:
        if heading := _heading(line.text):
            sections.append((heading, [TextLine("", line.page)]))
        elif line.text.strip():
            sections[-1][1].append(line)

    # Text before the first heading (title, notice) belongs with the first section.
    if len(sections) > 1:
        preamble = sections.pop(0)[1]
        heading, body = sections[0]
        sections[0] = (heading, [body[0], *preamble, *body[1:]])

    chunks: list[Chunk] = []
    for heading, body in sections:
        for text, page in _split(body, max_tokens, overlap_tokens):
            chunks.append(Chunk(len(chunks), text, heading, page, estimate_tokens(text)))
    return chunks


def _sentences(lines: list[TextLine], max_tokens: int) -> list[tuple[str, int | None]]:
    """Join wrapped lines, then split into sentences that remember their starting page."""
    text, page_at = "", []
    for line in lines:
        page_at.append((len(text), line.page))
        text += line.text.strip() + " "
    result: list[tuple[str, int | None]] = []
    position = 0
    max_words = max(1, int(max_tokens * 0.75))
    for sentence in _SENTENCE_END.split(text.strip()):
        start = text.find(sentence, position)
        position = start + len(sentence)
        page = next((p for offset, p in reversed(page_at) if offset <= start), None)
        words = sentence.split()
        # A single run-on "sentence" may exceed the limit by itself.
        for i in range(0, len(words), max_words):
            result.append((" ".join(words[i : i + max_words]), page))
    return result


def _split(
    lines: list[TextLine], max_tokens: int, overlap_tokens: int
) -> list[tuple[str, int | None]]:
    pieces: list[tuple[str, int | None]] = []
    current: list[tuple[str, int | None]] = []
    size = 0
    # The heading's page is the right citation for the section's first chunk.
    section_page = lines[0].page if lines else None
    for sentence, page in _sentences(lines, max_tokens):
        tokens = estimate_tokens(sentence)
        if current and size + tokens > max_tokens:
            pieces.append((" ".join(s for s, _ in current), current[0][1]))
            kept: list[tuple[str, int | None]] = []
            kept_size = 0
            for previous in reversed(current):
                previous_tokens = estimate_tokens(previous[0])
                if kept_size + previous_tokens > min(overlap_tokens, max_tokens - tokens):
                    break
                kept.insert(0, previous)
                kept_size += previous_tokens
            current, size = kept, kept_size
        current.append((sentence, page))
        size += tokens
    if current:
        pieces.append((" ".join(s for s, _ in current), current[0][1]))
    if pieces and section_page is not None:
        pieces[0] = (pieces[0][0], section_page)
    return [(text, page) for text, page in pieces if text]
