"""Embedding providers. Both return unit vectors of EMBEDDING_DIMENSIONS."""

import hashlib
import math
import re
from functools import cached_property
from typing import Protocol

from app.core.config import EMBEDDING_DIMENSIONS, Settings


class EmbeddingProvider(Protocol):
    name: str
    is_mock: bool
    min_similarity: float  # below this cosine similarity, text is treated as unrelated
    min_answer_similarity: float  # an answer less similar than this misses the question

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class FastEmbedProvider:
    """Local ONNX model. No API key, and text never leaves the machine."""

    is_mock = False
    min_similarity = 0.55
    min_answer_similarity = 0.45

    def __init__(self, model: str, cache_dir: str | None) -> None:
        self.name = f"fastembed:{model}"
        self._model_name = model
        self._cache_dir = cache_dir

    @cached_property
    def _model(self):
        from fastembed import TextEmbedding  # imported late: loading ONNX is slow

        return TextEmbedding(self._model_name, cache_dir=self._cache_dir, threads=2)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._check(v.tolist()) for v in self._model.passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self._check(next(iter(self._model.query_embed(text))).tolist())

    @staticmethod
    def _check(vector: list[float]) -> list[float]:
        if len(vector) != EMBEDDING_DIMENSIONS:
            raise ValueError(
                f"Embedding model returned {len(vector)} dimensions; expected "
                f"{EMBEDDING_DIMENSIONS}. Changing dimensions needs a migration."
            )
        return vector


class HashEmbeddingProvider:
    """MOCK for automated tests: hashed word stems. Captures word overlap, not meaning."""

    name = "hash:mock-v1"
    is_mock = True
    min_similarity = 0.05
    min_answer_similarity = -1.0  # word overlap says nothing about whether a question is answered

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIMENSIONS
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            stem = re.sub(r"(ing|ed|es|s)$", "", word) if len(word) > 4 else word
            digest = hashlib.sha256(stem.encode()).digest()
            sign = 1 if digest[4] % 2 else -1
            vector[int.from_bytes(digest[:4]) % EMBEDDING_DIMENSIONS] += sign
        norm = math.sqrt(sum(v * v for v in vector))
        if norm == 0:
            vector[0] = norm = 1.0
        return [v / norm for v in vector]


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "hash":
        return HashEmbeddingProvider()
    return FastEmbedProvider(settings.embedding_model, settings.embedding_cache_dir)
