"""Hybrid retrieval with a relevance gate.

Vector similarity alone can't tell "home office allowance" from "Mars travel allowance": both
sit near benefits text. So a passage must also contain enough of the question's distinctive
words, weighted by how rare each is in the knowledge base. A word that appears nowhere
("Mars") counts most against a match.
"""

import math
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, literal_column, select
from sqlalchemy.orm import Session

from app.db.models import KnowledgeChunk, KnowledgeDocument
from app.rag.embeddings import EmbeddingProvider

CANDIDATES = 24
DEPARTMENT_BOOST = 0.05
COVERAGE_WEIGHT = 0.35


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: int
    document_id: int
    title: str
    department: str
    category: str
    source_filename: str
    version: str
    effective_date: date
    section: str | None
    page: int | None
    content: str
    similarity: float
    coverage: float
    score: float


class Retriever:
    def __init__(
        self,
        embedder: EmbeddingProvider,
        *,
        top_k: int,
        min_similarity: float | None,
        min_coverage: float,
    ) -> None:
        self._embedder = embedder
        self._top_k = top_k
        self._min_similarity = embedder.min_similarity if min_similarity is None else min_similarity
        self._min_coverage = min_coverage

    def search(
        self, session: Session, query: str, department: str | None = None
    ) -> list[RetrievedChunk]:
        """Best passages first. Empty when nothing is relevant enough to answer from."""
        weights = self._term_weights(session, query)
        distance = KnowledgeChunk.embedding.cosine_distance(self._embedder.embed_query(query))
        lexemes = func.tsvector_to_array(KnowledgeChunk.search_vector)
        rows = session.execute(
            select(KnowledgeChunk, KnowledgeDocument, distance, lexemes)
            .join(KnowledgeDocument)
            .where(KnowledgeDocument.is_current)
            .order_by(distance)
            .limit(CANDIDATES)
        ).all()

        results = []
        total = sum(weights.values())
        for chunk, document, dist, words in rows:
            similarity = 1 - float(dist)
            matched = sum(w for term, w in weights.items() if term in set(words))
            coverage = matched / total if total else 0.0
            if similarity < self._min_similarity or coverage < self._min_coverage:
                continue
            score = similarity + COVERAGE_WEIGHT * coverage
            if department and document.department == department:
                score += DEPARTMENT_BOOST
            results.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=document.id,
                    title=document.title,
                    department=document.department,
                    category=document.category,
                    source_filename=document.source_filename,
                    version=document.version,
                    effective_date=document.effective_date,
                    section=chunk.section,
                    page=chunk.page_number,
                    content=chunk.content,
                    similarity=round(similarity, 4),
                    coverage=round(coverage, 4),
                    score=round(score, 4),
                )
            )
        results.sort(key=lambda r: r.score, reverse=True)
        return results[: self._top_k]

    @staticmethod
    def _term_weights(session: Session, query: str) -> dict[str, float]:
        """Inverse document frequency of each stemmed query term; stop words are dropped."""
        terms = session.scalar(
            select(
                func.tsvector_to_array(
                    func.to_tsvector(literal_column("'english'::regconfig"), query)
                )
            )
        )
        total = session.scalar(select(func.count()).select_from(KnowledgeChunk)) or 0
        weights = {}
        for term in terms or []:
            # Terms are already stemmed, hence 'simple'. Uses the GIN index.
            matcher = func.plainto_tsquery(literal_column("'simple'::regconfig"), term)
            matches = session.scalar(
                select(func.count())
                .select_from(KnowledgeChunk)
                .where(KnowledgeChunk.search_vector.op("@@")(matcher))
            )
            weights[term] = math.log((total + 1) / ((matches or 0) + 0.5))
        return {t: max(w, 0.01) for t, w in weights.items()}
