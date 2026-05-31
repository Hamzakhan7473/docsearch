"""Background ingestion of uploaded files into IndexStore."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import numpy as np

from docsearch.chunker import chunk_text, read_file
from docsearch.embedder import Embedder
from docsearch.index_store import IndexStore
from docsearch.jobs import JobStore

logger = logging.getLogger(__name__)

BATCH_SIZE = 64
INDEX_LOCK = threading.Lock()


def chunk_uploaded_file(
    file_path: Path,
    *,
    job_id: str,
    filename: str,
    stored_path: str,
    target_words: int = 180,
    overlap: int = 40,
) -> list[dict]:
    raw = read_file(file_path)
    pieces = chunk_text(raw, target_words=target_words, overlap=overlap)
    metas: list[dict] = []
    for index, text in enumerate(pieces):
        metas.append(
            {
                "path": stored_path,
                "filename": filename,
                "job_id": job_id,
                "chunk_id": f"{job_id}#{index}",
                "text": text,
            }
        )
    return metas


def ingest_uploaded_file(
    job_id: str,
    file_path: Path,
    *,
    index_store: IndexStore,
    job_store: JobStore,
    embedder: Embedder,
    filename: str,
    stored_path: str,
) -> None:
    """Run in a FastAPI BackgroundTask (sync)."""
    job_store.update(job_id, status="processing", error=None)
    try:
        metas = chunk_uploaded_file(
            file_path,
            job_id=job_id,
            filename=filename,
            stored_path=stored_path,
        )
        if not metas:
            job_store.update(job_id, status="indexed", chunks=0)
            return

        texts = [m["text"] for m in metas]
        vectors_list: list[np.ndarray] = []
        for start in range(0, len(texts), BATCH_SIZE):
            batch = texts[start : start + BATCH_SIZE]
            vectors_list.append(
                embedder.embed_documents(batch, batch_size=BATCH_SIZE, show_progress=False)
            )
        vectors = np.vstack(vectors_list)

        with INDEX_LOCK:
            index_store.add(vectors, metas)
            index_store.save()

        job_store.update(job_id, status="indexed", chunks=len(metas), error=None)
    except Exception as exc:
        logger.exception("Ingest failed for job %s", job_id)
        job_store.update(job_id, status="error", error=str(exc))


def delete_uploaded_file(
    job_id: str,
    *,
    index_store: IndexStore,
    job_store: JobStore,
    embedder: Embedder,
    data_dir: Path,
) -> None:
    """
    Remove a file's chunks and rebuild the turbovec index from remaining metadata.

  This is O(n) over the corpus: turbovec's basic TurboQuantIndex has no per-row
  delete, so we drop matching metadata rows and re-embed all remaining chunk
  texts before saving a fresh index.
    """
    job = job_store.get(job_id)
    if job is None:
        return

    stored_path = job.get("stored_path")
    with INDEX_LOCK:
        index_store.rebuild_without_job(job_id, embedder)
        index_store.save()

    job_store.delete(job_id)

    if stored_path:
        path = data_dir / stored_path
        if path.is_file():
            path.unlink()
