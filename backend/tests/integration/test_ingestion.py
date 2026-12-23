import shutil

import pytest
from app.db.models import KnowledgeChunk, KnowledgeDocument
from app.rag.embeddings import HashEmbeddingProvider
from app.rag.ingestion import Ingestor
from app.rag.retrieval import Retriever
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tests.conftest import ROOT

DOC = """---
title: Pet Policy
version: "{version}"
effective_date: 2026-01-01
---
## 1. Dogs
{body}
"""


@pytest.fixture
def session(admin_session: Session):
    """Everything these tests change is rolled back."""
    yield admin_session
    admin_session.rollback()


@pytest.fixture
def ingestor() -> Ingestor:
    return Ingestor(HashEmbeddingProvider(), 700, 100)


def totals(session):
    return (
        session.scalar(select(func.count()).select_from(KnowledgeDocument)),
        session.scalar(select(func.count()).select_from(KnowledgeChunk)),
    )


def write(root, version="1.0", body="Dogs may visit on Fridays."):
    (root / "hr").mkdir(exist_ok=True)
    (root / "hr" / "pets.md").write_text(DOC.format(version=version, body=body), encoding="utf-8")


def test_running_again_changes_nothing(session, ingestor):
    before = totals(session)
    report = ingestor.ingest_directory(session, ROOT / "knowledge_base")
    assert (len(report.unchanged), report.added, report.updated) == (12, [], [])
    assert totals(session) == before


def test_edit_new_version_and_rollback(session, ingestor, tmp_path):
    write(tmp_path)
    assert ingestor.ingest_directory(session, tmp_path).added == ["hr/pets.md"]
    write(tmp_path, body="Dogs may visit on Mondays.")
    assert ingestor.ingest_directory(session, tmp_path).updated == ["hr/pets.md"]
    write(tmp_path, version="2.0", body="Dogs may not visit.")
    assert ingestor.ingest_directory(session, tmp_path).added == ["hr/pets.md"]

    documents = session.scalars(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.source_filename == "hr/pets.md")
        .order_by(KnowledgeDocument.version)
    ).all()
    assert [(d.version, d.is_current, len(d.chunks)) for d in documents] == [
        ("1.0", False, 1),
        ("2.0", True, 1),
    ]
    retriever = Retriever(HashEmbeddingProvider(), top_k=5, min_similarity=None, min_coverage=0.4)
    found = retriever.search(session, "Can dogs visit?")
    assert [c.version for c in found] == ["2.0"]  # superseded text is never retrieved

    write(tmp_path, body="Dogs may visit on Mondays.")
    ingestor.ingest_directory(session, tmp_path)
    session.expire_all()
    assert [d.is_current for d in documents] == [True, False]


def test_changed_settings_reindex(session, tmp_path):
    write(tmp_path)
    Ingestor(HashEmbeddingProvider(), 700, 100).ingest_directory(session, tmp_path)
    report = Ingestor(HashEmbeddingProvider(), 500, 50).ingest_directory(session, tmp_path)
    assert report.updated == ["hr/pets.md"]


def test_bad_files_are_reported_and_do_not_stop_the_rest(session, ingestor, tmp_path):
    write(tmp_path)
    (tmp_path / "hr" / "broken.pdf").write_bytes(b"not a pdf")
    (tmp_path / "hr" / "empty.txt").write_text("")
    (tmp_path / "hr" / "ignored.exe").write_bytes(b"MZ")
    report = ingestor.ingest_directory(session, tmp_path)
    assert report.added == ["hr/pets.md"]
    assert set(report.failed) == {"hr/broken.pdf", "hr/empty.txt"}


def test_missing_directory_and_prune(session, ingestor, tmp_path):
    with pytest.raises(FileNotFoundError):
        ingestor.ingest_directory(session, tmp_path / "nowhere")
    write(tmp_path)
    ingestor.ingest_directory(session, tmp_path)
    shutil.rmtree(tmp_path / "hr")
    assert "hr/pets.md" not in ingestor.ingest_directory(session, tmp_path).removed
    assert "hr/pets.md" in ingestor.ingest_directory(session, tmp_path, prune=True).removed
    assert totals(session) == (0, 0)
    # With no documents, retrieval finds nothing rather than failing.
    retriever = Retriever(HashEmbeddingProvider(), top_k=5, min_similarity=None, min_coverage=0.4)
    assert retriever.search(session, "leave policy") == []


def test_department_preference(session):
    retriever = Retriever(HashEmbeddingProvider(), top_k=24, min_similarity=-1, min_coverage=-1)
    for department in ("HR", "IT"):
        neutral = {c.chunk_id: c.score for c in retriever.search(session, "security")}
        boosted = retriever.search(session, "security", department)
        assert any(
            c.department == department and c.score > neutral.get(c.chunk_id, 0) for c in boosted
        )
