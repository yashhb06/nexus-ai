"""Load HR/IT documents into pgvector.

Idempotent: a document is identified by filename and version, and skipped when its content
hash and index settings are unchanged. Edited content replaces that version's chunks; a new
version supersedes the old one.
"""

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import yaml
from docx import Document as DocxDocument
from pypdf import PdfReader
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.db.models import KnowledgeChunk, KnowledgeDocument
from app.rag.chunking import TextLine, chunk_lines
from app.rag.embeddings import EmbeddingProvider

_PAGE_FOOTER = re.compile(r"^\s*page \d+(?: of \d+)?\s*$", re.I)
_FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)


class DocumentError(ValueError):
    """The document can't be ingested; the message says why."""


@dataclass
class LoadedDocument:
    lines: list[TextLine]
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass
class IngestionReport:
    added: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)


def _keyword_metadata(keywords: str | None) -> dict[str, str]:
    """Parse 'department=HR; version=2.1' from PDF/DOCX document properties."""
    pairs = (part.split("=", 1) for part in (keywords or "").split(";") if "=" in part)
    return {key.strip(): value.strip() for key, value in pairs}


def _load_pdf(path: Path) -> LoadedDocument:
    reader = PdfReader(path)
    info = reader.metadata or {}
    metadata = _keyword_metadata(info.get("/Keywords"))
    if title := info.get("/Title"):
        metadata["title"] = str(title)
    lines = [
        TextLine(line, number)
        for number, page in enumerate(reader.pages, 1)
        for line in page.extract_text().splitlines()
    ]
    return LoadedDocument(lines, metadata)


def _load_docx(path: Path) -> LoadedDocument:
    document = DocxDocument(str(path))
    metadata = _keyword_metadata(document.core_properties.keywords)
    if document.core_properties.title:
        metadata["title"] = document.core_properties.title
    # DOCX has no fixed pages, so none are recorded rather than guessed.
    return LoadedDocument([TextLine(p.text) for p in document.paragraphs], metadata)


def _load_text(path: Path) -> LoadedDocument:
    content = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    metadata: dict[str, str] = {}
    if match := _FRONT_MATTER.match(content):
        parsed = yaml.safe_load(match.group(1))
        if not isinstance(parsed, dict):
            raise DocumentError("front matter is not a set of key: value lines")
        metadata = {str(k): str(v) for k, v in parsed.items()}
        content = content[match.end() :]
    return LoadedDocument([TextLine(line) for line in content.splitlines()], metadata)


LOADERS: dict[str, Callable[[Path], LoadedDocument]] = {
    ".pdf": _load_pdf,
    ".docx": _load_docx,
    ".txt": _load_text,
    ".md": _load_text,
}


def clean_lines(lines: list[TextLine]) -> list[TextLine]:
    cleaned = []
    for line in lines:
        value = re.sub(r"[\x00-\x08\x0b-\x1f\u200b-\u200f\ufeff]", "", line.text)
        value = re.sub(r"\s+", " ", value).strip().removeprefix("> ")
        if value and not _PAGE_FOOTER.match(value):
            cleaned.append(TextLine(value, line.page))
    return cleaned


class Ingestor:
    def __init__(
        self, embedder: EmbeddingProvider, chunk_size_tokens: int, chunk_overlap_tokens: int
    ) -> None:
        self._embedder = embedder
        self._size = chunk_size_tokens
        self._overlap = chunk_overlap_tokens
        self._signature = f"{embedder.name}|{chunk_size_tokens}/{chunk_overlap_tokens}"

    def ingest_directory(
        self, session: Session, root: Path, *, prune: bool = False
    ) -> IngestionReport:
        """Ingest <root>/hr and <root>/it. One bad file is reported and doesn't stop the rest."""
        if not root.is_dir():
            raise FileNotFoundError(f"Knowledge base directory not found: {root}")
        # Two simultaneous runs would otherwise both insert the same document.
        session.execute(text("SELECT pg_advisory_xact_lock(727002)"))

        report = IngestionReport()
        seen: set[str] = set()
        for department in ("hr", "it"):
            for path in sorted((root / department).glob("*")):
                if path.suffix.lower() not in LOADERS:
                    continue
                name = f"{department}/{path.name}"
                seen.add(name)
                try:
                    with session.begin_nested():
                        status = self._ingest_file(session, path, name, department.upper())
                    getattr(report, status).append(name)
                except Exception as exc:  # parsers raise many types for corrupt files
                    report.failed[name] = f"{type(exc).__name__}: {exc}"
        if prune:
            for document in session.scalars(select(KnowledgeDocument)):
                if document.source_filename not in seen:
                    report.removed.append(document.source_filename)
                    session.delete(document)
        return report

    def _ingest_file(self, session: Session, path: Path, name: str, department: str) -> str:
        content_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        loaded = LOADERS[path.suffix.lower()](path)
        meta = loaded.metadata
        version = meta.get("version", "1.0")

        document = session.scalar(
            select(KnowledgeDocument).where(
                KnowledgeDocument.source_filename == name, KnowledgeDocument.version == version
            )
        )
        if (
            document
            and document.is_current
            and document.content_hash == content_hash
            and document.index_signature == self._signature
        ):
            return "unchanged"

        chunks = chunk_lines(clean_lines(loaded.lines), self._size, self._overlap)
        if not chunks:
            raise DocumentError("no text could be extracted")
        title = meta.get("title") or path.stem.replace("_", " ").title()
        # Title and section give short passages the context they need to be found.
        search_texts = [f"{title}. {c.section or ''}\n{c.content}" for c in chunks]
        embeddings = self._embedder.embed_documents(search_texts)

        status = "updated" if document else "added"
        if document is None:
            document = KnowledgeDocument(source_filename=name, version=version)
            session.add(document)
        document.title = title
        document.department = meta.get("department", department).upper()
        document.category = meta.get("category", "General")
        document.effective_date = self._effective_date(meta, path)
        document.content_hash = content_hash
        document.index_signature = self._signature
        document.is_current = True
        session.flush()

        session.execute(delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document.id))
        session.add_all(
            KnowledgeChunk(
                document_id=document.id,
                chunk_index=chunk.index,
                section=chunk.section,
                page_number=chunk.page,
                content=chunk.content,
                token_count=chunk.token_count,
                search_text=search_text,
                embedding=embedding,
            )
            for chunk, search_text, embedding in zip(chunks, search_texts, embeddings, strict=True)
        )
        for other in session.scalars(
            select(KnowledgeDocument).where(
                KnowledgeDocument.source_filename == name, KnowledgeDocument.id != document.id
            )
        ):
            other.is_current = False
        session.flush()
        return status

    @staticmethod
    def _effective_date(meta: dict[str, str], path: Path) -> date:
        if value := meta.get("effective_date"):
            return date.fromisoformat(value[:10])
        return datetime.fromtimestamp(path.stat().st_mtime).date()
