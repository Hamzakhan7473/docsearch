"""Read documents from disk and split them into word-windowed chunks."""

from __future__ import annotations

import warnings
from collections.abc import Iterator
from pathlib import Path
from typing import TypedDict

from pypdf import PdfReader

SUPPORTED_SUFFIXES = frozenset({".txt", ".md", ".pdf"})


class DocumentChunk(TypedDict):
    path: str
    chunk_id: str
    text: str


def read_file(path: Path | str) -> str:
    """Read a supported file as plain text (.txt, .md) or concatenated PDF pages."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError(
            f"Unsupported file type {suffix!r} for {path.name} "
            f"(supported: {', '.join(sorted(SUPPORTED_SUFFIXES))})"
        )
    if suffix == ".pdf":
        reader = PdfReader(str(path))
        parts: list[str] = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                parts.append(text)
        return "\n\n".join(parts)
    return path.read_text(encoding="utf-8", errors="replace")


def chunk_text(
    text: str,
    target_words: int = 180,
    overlap: int = 40,
) -> list[str]:
    """Split text into overlapping word windows, dropping empty chunks."""
    if target_words <= 0:
        raise ValueError("target_words must be positive")
    if overlap < 0 or overlap >= target_words:
        raise ValueError("overlap must be >= 0 and < target_words")

    words = text.split()
    if not words:
        return []

    if len(words) <= target_words:
        single = " ".join(words).strip()
        return [single] if single else []

    step = target_words - overlap
    chunks: list[str] = []
    start = 0
    while start < len(words):
        piece = " ".join(words[start : start + target_words]).strip()
        if piece:
            chunks.append(piece)
        if start + target_words >= len(words):
            break
        start += step
    return chunks


def iter_documents(
    folder: Path | str,
    *,
    target_words: int = 180,
    overlap: int = 40,
) -> Iterator[DocumentChunk]:
    """Walk folder recursively, yielding chunked dicts for each supported file."""
    root = Path(folder).resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"Not a directory: {root}")

    found_supported = False

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue

        suffix = path.suffix.lower()
        if suffix not in SUPPORTED_SUFFIXES:
            if suffix:
                warnings.warn(
                    f"Skipping unsupported file: {path.relative_to(root)}",
                    stacklevel=1,
                )
            continue

        found_supported = True
        rel = str(path.relative_to(root))

        try:
            raw = read_file(path)
        except Exception as exc:
            warnings.warn(
                f"Failed to read {rel}: {exc}",
                stacklevel=1,
            )
            continue

        for index, text in enumerate(
            chunk_text(raw, target_words=target_words, overlap=overlap)
        ):
            yield {
                "path": rel,
                "chunk_id": f"{rel}#{index}",
                "text": text,
            }

    if not found_supported:
        raise FileNotFoundError(
            f"No supported files in {root} "
            f"(supported: {', '.join(sorted(SUPPORTED_SUFFIXES))})"
        )
