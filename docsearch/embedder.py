"""Local embedding model wrapper (sentence-transformers, no API keys)."""

from __future__ import annotations

import numpy as np
from sentence_transformers import SentenceTransformer

DEFAULT_MODEL = "BAAI/bge-base-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
BGE_DIM = 768


class Embedder:
    """Lazy-loaded BGE embedder with query instruction prefixing."""

    def __init__(self, model_name: str = DEFAULT_MODEL) -> None:
        self.model_name = model_name
        self._model: SentenceTransformer | None = None

    @property
    def dim(self) -> int:
        return BGE_DIM

    def _get_model(self) -> SentenceTransformer:
        if self._model is None:
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed_documents(
        self,
        texts: list[str],
        *,
        batch_size: int = 32,
        show_progress: bool = False,
    ) -> np.ndarray:
        """Encode document passages (no instruction prefix). Shape (n, 768), L2-normalized."""
        if not texts:
            return np.empty((0, self.dim), dtype=np.float32)
        vectors = self._get_model().encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=show_progress,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return np.asarray(vectors, dtype=np.float32)

    def embed_query(self, text: str) -> np.ndarray:
        """Encode a search query with the BGE v1.5 instruction prefix. Shape (768,), L2-normalized."""
        prefixed = f"{QUERY_PREFIX}{text}"
        vectors = self._get_model().encode(
            [prefixed],
            batch_size=1,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return np.asarray(vectors[0], dtype=np.float32)
