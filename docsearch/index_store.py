"""TurboVec persistence: TurboQuantIndex + parallel JSON metadata."""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
from turbovec import TurboQuantIndex

INDEX_FILE = "index.tq"
META_FILE = "meta.json"
CONFIG_FILE = "config.json"
BATCH_SIZE = 64

REQUIRED_META_KEYS = frozenset({"path", "chunk_id", "text"})


class IndexStore:
    """TurboQuant vector index with row-aligned metadata (list index == turbovec row)."""

    def __init__(
        self,
        dim: int = 768,
        bit_width: int = 4,
        data_dir: str | Path = "./.docsearch",
    ) -> None:
        self.dim = dim
        self.bit_width = bit_width
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._index = TurboQuantIndex(dim=dim, bit_width=bit_width)
        self._metas: list[dict] = []

    @property
    def count(self) -> int:
        return len(self._metas)

    def exists(self) -> bool:
        return (self.data_dir / INDEX_FILE).is_file()

    @classmethod
    def exists_at(cls, data_dir: str | Path) -> bool:
        return (Path(data_dir) / INDEX_FILE).is_file()

    @classmethod
    def load_or_create(cls, data_dir: str | Path, *, dim: int = 768, bit_width: int = 4) -> IndexStore:
        data_dir = Path(data_dir)
        if cls.exists_at(data_dir):
            return cls.load(data_dir)
        return cls(dim=dim, bit_width=bit_width, data_dir=data_dir)

    def add(self, vectors: np.ndarray, metas: list[dict]) -> None:
        """Append vectors to the index and extend metadata (position == row index)."""
        vectors = np.asarray(vectors, dtype=np.float32)
        if vectors.ndim != 2:
            raise ValueError("vectors must have shape (n, dim)")
        if vectors.shape[1] != self.dim:
            raise ValueError(f"expected dim {self.dim}, got {vectors.shape[1]}")
        if len(metas) != vectors.shape[0]:
            raise ValueError("len(metas) must match number of vectors")

        for meta in metas:
            missing = REQUIRED_META_KEYS - meta.keys()
            if missing:
                raise ValueError(f"each meta dict must include {missing}")

        self._index.add(vectors)
        self._metas.extend(metas)

    def metas_for_job(self, job_id: str) -> list[dict]:
        return [m for m in self._metas if m.get("job_id") == job_id]

    def rebuild_without_job(self, job_id: str, embedder) -> None:
        """
        Drop all chunks for job_id and rebuild the index from remaining metadata.

        O(n) over the remaining corpus: re-embeds every kept chunk's text because
        TurboQuantIndex does not support single-row removal.
        """
        remaining = [m for m in self._metas if m.get("job_id") != job_id]
        self._rebuild_from_metas(remaining, embedder)

    def rebuild_all(self, embedder) -> None:
        """Rebuild the entire index from current metadata (O(n) re-embed)."""
        self._rebuild_from_metas(list(self._metas), embedder)

    def _rebuild_from_metas(self, metas: list[dict], embedder) -> None:
        self._metas = []
        self._index = TurboQuantIndex(dim=self.dim, bit_width=self.bit_width)
        if not metas:
            return

        texts = [m["text"] for m in metas]
        vectors_list: list[np.ndarray] = []
        for start in range(0, len(texts), BATCH_SIZE):
            batch = texts[start : start + BATCH_SIZE]
            vectors_list.append(
                embedder.embed_documents(batch, batch_size=BATCH_SIZE, show_progress=False)
            )
        vectors = np.vstack(vectors_list)
        self.add(vectors, metas)

    def search(
        self,
        query_vec: np.ndarray,
        k: int = 10,
    ) -> list[dict]:
        """Search and return hits with score, path, chunk_id, and text."""
        if len(self._metas) == 0:
            return []

        query = np.asarray(query_vec, dtype=np.float32)
        if query.ndim == 1:
            query = query.reshape(1, -1)
        elif query.ndim != 2:
            raise ValueError("query_vec must be 1-D or 2-D")

        scores, indices = self._index.search(query, k=min(k, len(self._metas)))
        score_row = np.asarray(scores).reshape(-1)
        index_row = np.asarray(indices).reshape(-1)

        hits: list[dict] = []
        for score, row_idx in zip(score_row, index_row, strict=False):
            row = int(row_idx)
            if row < 0 or row >= len(self._metas):
                continue
            meta = self._metas[row]
            hits.append(
                {
                    "score": float(score),
                    "path": meta["path"],
                    "chunk_id": meta["chunk_id"],
                    "text": meta["text"],
                    "filename": meta.get("filename"),
                }
            )
        return hits

    def save(self) -> None:
        """Atomically write index.tq, meta.json, and config.json under data_dir."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        config = {
            "dim": self.dim,
            "bit_width": self.bit_width,
            "count": len(self._metas),
        }

        index_tmp = self.data_dir / f"{INDEX_FILE}.tmp"
        meta_tmp = self.data_dir / f"{META_FILE}.tmp"
        config_tmp = self.data_dir / f"{CONFIG_FILE}.tmp"

        self._index.write(str(index_tmp))
        with open(meta_tmp, "w", encoding="utf-8") as f:
            json.dump(self._metas, f, indent=2)
        with open(config_tmp, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)

        index_tmp.replace(self.data_dir / INDEX_FILE)
        meta_tmp.replace(self.data_dir / META_FILE)
        config_tmp.replace(self.data_dir / CONFIG_FILE)

    @classmethod
    def load(cls, data_dir: str | Path) -> IndexStore:
        """Load index.tq, meta.json, and config.json from data_dir."""
        data_dir = Path(data_dir)
        config_path = data_dir / CONFIG_FILE
        meta_path = data_dir / META_FILE
        index_path = data_dir / INDEX_FILE

        if not index_path.is_file():
            raise FileNotFoundError(f"No index at {data_dir}. Run ingest first.")

        with open(config_path, encoding="utf-8") as f:
            cfg = json.load(f)

        store = cls(
            dim=int(cfg["dim"]),
            bit_width=int(cfg["bit_width"]),
            data_dir=data_dir,
        )
        store._index = TurboQuantIndex.load(str(index_path))
        with open(meta_path, encoding="utf-8") as f:
            store._metas = json.load(f)
        return store
