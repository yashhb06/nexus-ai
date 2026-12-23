"""Citations are built only from retrieved rows, so they can't name a document that isn't there."""

import re

from pydantic import BaseModel

from app.rag.retrieval import RetrievedChunk

_MARKER = re.compile(r"\[(\d{1,2})\]")


class Citation(BaseModel):
    number: int  # matches the [n] marker in the answer
    document_id: int
    title: str
    department: str
    section: str | None
    page: int | None
    version: str
    effective_date: str
    source_filename: str
    excerpt: str


def cited_numbers(text: str) -> list[int]:
    """Markers in order of first appearance."""
    return list(dict.fromkeys(int(n) for n in _MARKER.findall(text)))


def build_citations(text: str, chunks: list[RetrievedChunk]) -> tuple[str, list[Citation]]:
    """Renumber markers 1..n in order of appearance and return the matching citations.

    Raises ValueError if a marker doesn't correspond to a retrieved passage.
    """
    numbers = cited_numbers(text)
    if invalid := [n for n in numbers if not 1 <= n <= len(chunks)]:
        raise ValueError(f"citation markers without a source: {invalid}")
    renumbered = {old: new for new, old in enumerate(numbers, 1)}
    citations = []
    for old, new in renumbered.items():
        chunk = chunks[old - 1]
        excerpt = chunk.content if len(chunk.content) <= 420 else chunk.content[:417] + "..."
        citations.append(
            Citation(
                number=new,
                document_id=chunk.document_id,
                title=chunk.title,
                department=chunk.department,
                section=chunk.section,
                page=chunk.page,
                version=chunk.version,
                effective_date=chunk.effective_date.isoformat(),
                source_filename=chunk.source_filename,
                excerpt=excerpt,
            )
        )
    return _MARKER.sub(lambda m: f"[{renumbered[int(m.group(1))]}]", text), citations
