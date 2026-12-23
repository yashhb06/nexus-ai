from sqlalchemy import func, select

from app.db.models import KnowledgeChunk, KnowledgeDocument
from app.db.session import Database
from app.rag.embeddings import EmbeddingProvider
from app.schemas.api import (
    KnowledgeDocumentResponse,
    KnowledgeHealthResponse,
    KnowledgeListResponse,
)


class KnowledgeService:
    def __init__(self, database: Database, embedder: EmbeddingProvider) -> None:
        self._database = database
        self._embedder = embedder

    def documents(self) -> KnowledgeListResponse:
        with self._database.session() as session:
            rows = session.execute(
                select(KnowledgeDocument, func.count(KnowledgeChunk.id))
                .outerjoin(KnowledgeChunk)
                .where(KnowledgeDocument.is_current)
                .group_by(KnowledgeDocument.id)
                .order_by(KnowledgeDocument.department, KnowledgeDocument.title)
            ).all()
            documents = [
                KnowledgeDocumentResponse(
                    id=d.id,
                    title=d.title,
                    department=d.department,
                    category=d.category,
                    source_filename=d.source_filename,
                    version=d.version,
                    effective_date=d.effective_date,
                    chunk_count=count,
                    # Vectors from another model can't be compared with today's queries.
                    status="indexed"
                    if count and d.index_signature.startswith(f"{self._embedder.name}|")
                    else "needs_reindex",
                    updated_at=d.updated_at,
                )
                for d, count in rows
            ]
        return KnowledgeListResponse(count=len(documents), documents=documents)

    def health(self) -> KnowledgeHealthResponse:
        documents = self.documents().documents
        if not documents:
            status = "empty"
        elif any(d.status != "indexed" for d in documents):
            status = "needs_reindex"
        else:
            status = "ok"
        return KnowledgeHealthResponse(
            status=status,
            documents=len(documents),
            chunks=sum(d.chunk_count for d in documents),
            embedding_provider=self._embedder.name,
            is_mock=self._embedder.is_mock,
        )
