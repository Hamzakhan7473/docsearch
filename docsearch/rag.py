"""RAG stack: TurboQuantVectorStore retriever + local Ollama LLM."""

from __future__ import annotations

import hashlib
import json
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docsearch.chunker import SUPPORTED_SUFFIXES, iter_documents

BGE_MODEL = "BAAI/bge-base-en-v1.5"
BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
DEFAULT_RAG_DIR = Path("./.docsearch_rag")
MANIFEST_FILE = "manifest.json"
INDEX_FILE = "index.tvim"
DOCSTORE_FILE = "docstore.json"
DEFAULT_SNIPPET_LEN = 200

RAG_PROMPT = """Answer using ONLY the context below. Cite the source path for each claim.
If the answer isn't in the context, say so.

Context:
{context}

Q: {question}"""


def _require_rag_deps() -> None:
    try:
        import langchain_core  # noqa: F401
        import langchain_huggingface  # noqa: F401
        from turbovec.langchain import TurboQuantVectorStore  # noqa: F401
    except ImportError as exc:
        raise ImportError(
            "RAG mode requires: pip install "
            '"turbovec[langchain]" langchain langchain-huggingface langchain-community'
        ) from exc


def _make_embeddings():
    _require_rag_deps()
    from langchain_huggingface import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(
        model_name=BGE_MODEL,
        encode_kwargs={"normalize_embeddings": True},
        query_encode_kwargs={
            "normalize_embeddings": True,
            "prompt": BGE_QUERY_PREFIX,
        },
    )


def _folder_fingerprint(folder: Path) -> str:
    """Hash of relative paths and mtimes for supported files under folder."""
    folder = folder.resolve()
    entries: list[str] = []
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
            rel = path.relative_to(folder)
            stat = path.stat()
            entries.append(f"{rel}:{stat.st_mtime_ns}:{stat.st_size}")
    digest = hashlib.sha256("\n".join(entries).encode()).hexdigest()
    return digest


def _rag_store_ready(data_dir: Path) -> bool:
    return (data_dir / INDEX_FILE).is_file() and (data_dir / DOCSTORE_FILE).is_file()


def build_store(
    folder: str | Path,
    *,
    bit_width: int = 4,
    data_dir: str | Path = DEFAULT_RAG_DIR,
) -> Any:
    """Build or load a TurboQuantVectorStore for all chunks under folder."""
    _require_rag_deps()
    from turbovec.langchain import TurboQuantVectorStore

    folder = Path(folder).resolve()
    data_dir = Path(data_dir).expanduser().resolve()
    embeddings = _make_embeddings()
    fingerprint = _folder_fingerprint(folder)
    manifest_path = data_dir / MANIFEST_FILE

    if _rag_store_ready(data_dir) and manifest_path.is_file():
        with open(manifest_path, encoding="utf-8") as f:
            manifest = json.load(f)
        if (
            manifest.get("fingerprint") == fingerprint
            and manifest.get("bit_width") == bit_width
            and manifest.get("source_folder") == str(folder)
        ):
            return TurboQuantVectorStore.load(str(data_dir), embedding=embeddings)

    chunks = list(iter_documents(folder))
    if not chunks:
        raise ValueError(f"No chunks produced from {folder}")

    texts = [c["text"] for c in chunks]
    metadatas = [{"path": c["path"], "chunk_id": c["chunk_id"]} for c in chunks]
    ids = [c["chunk_id"] for c in chunks]

    store = TurboQuantVectorStore.from_texts(
        texts=texts,
        embedding=embeddings,
        metadatas=metadatas,
        ids=ids,
        bit_width=bit_width,
    )

    data_dir.mkdir(parents=True, exist_ok=True)
    store.dump(data_dir)
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "source_folder": str(folder),
                "fingerprint": fingerprint,
                "bit_width": bit_width,
                "chunk_count": len(chunks),
            },
            f,
            indent=2,
        )
    return store


def _format_context(docs: list) -> str:
    parts: list[str] = []
    for doc in docs:
        path = doc.metadata.get("path", "unknown")
        parts.append(f"[{path}]\n{doc.page_content}")
    return "\n\n".join(parts)


def _snippet(text: str, max_len: int = DEFAULT_SNIPPET_LEN) -> str:
    one_line = " ".join(text.split())
    if len(one_line) <= max_len:
        return one_line
    return one_line[: max_len - 1] + "…"


def sources_from_docs(docs: list, *, max_len: int = DEFAULT_SNIPPET_LEN) -> list[dict[str, str]]:
    """Distinct sources with snippets for API / SSE payloads."""
    seen: set[str] = set()
    out: list[dict[str, str]] = []
    for doc in docs:
        path = doc.metadata.get("path")
        if not path or path in seen:
            continue
        seen.add(path)
        out.append({"path": path, "snippet": _snippet(doc.page_content, max_len)})
    return sorted(out, key=lambda s: s["path"])


def _distinct_paths(docs: list) -> list[str]:
    return [s["path"] for s in sources_from_docs(docs, max_len=10_000)]


def hits_to_context(hits: list[dict]) -> str:
    """Format IndexStore search hits as RAG context."""
    parts: list[str] = []
    for hit in hits:
        path = hit.get("path", "unknown")
        parts.append(f"[{path}]\n{hit['text']}")
    return "\n\n".join(parts)


def sources_from_hits(hits: list[dict], *, max_len: int = DEFAULT_SNIPPET_LEN) -> list[dict[str, str]]:
    """Distinct sources with snippets from index search hits."""
    seen: set[str] = set()
    out: list[dict[str, str]] = []
    for hit in hits:
        path = hit.get("path")
        if not path or path in seen:
            continue
        seen.add(path)
        out.append({"path": path, "snippet": _snippet(hit["text"], max_len)})
    return sorted(out, key=lambda s: s["path"])


@dataclass
class RAGRuntime:
    """Shared retriever LLM + prompt for CLI and HTTP streaming."""

    store: Any | None
    llm: Any
    prompt: Any
    llm_model: str
    default_k: int = 5

    def retrieve(self, question: str, k: int | None = None) -> tuple[list, str]:
        if self.store is None:
            raise RuntimeError("RAGRuntime has no vector store attached")
        k = k if k is not None else self.default_k
        retriever = self.store.as_retriever(search_kwargs={"k": k})
        docs = retriever.invoke(question)
        return docs, _format_context(docs)


def _chat_ollama(model: str) -> Any:
    try:
        from langchain_ollama import ChatOllama
    except ImportError:
        from langchain_community.chat_models import ChatOllama  # type: ignore[attr-defined]
    return ChatOllama(model=model)


def build_runtime(
    store: Any,
    *,
    k: int = 5,
    llm_model: str = "llama3.1",
) -> RAGRuntime:
    """Build LLM + prompt bound to a vector store (retriever created per request k)."""
    _require_rag_deps()
    from langchain_core.prompts import ChatPromptTemplate

    return RAGRuntime(
        store=store,
        llm=_chat_ollama(llm_model),
        prompt=ChatPromptTemplate.from_template(RAG_PROMPT),
        llm_model=llm_model,
        default_k=k,
    )


async def astream_answer(
    runtime: RAGRuntime,
    context: str,
    question: str,
) -> AsyncIterator[str]:
    """Stream LLM tokens for a prepared context + question."""
    chain = runtime.prompt | runtime.llm
    async for chunk in chain.astream({"context": context, "question": question}):
        content = getattr(chunk, "content", None)
        if content:
            yield content


def build_chain(
    store: Any,
    *,
    k: int = 5,
    llm_model: str = "llama3.1",
) -> Callable[[str], dict[str, Any]]:
    """Build a synchronous answer() for the CLI."""
    runtime = build_runtime(store, k=k, llm_model=llm_model)

    def answer(question: str) -> dict[str, Any]:
        docs, context = runtime.retrieve(question, k=k)
        from langchain_core.output_parsers import StrOutputParser

        response = (runtime.prompt | runtime.llm | StrOutputParser()).invoke(
            {"context": context, "question": question}
        )
        return {
            "answer": response,
            "sources": _distinct_paths(docs),
        }

    return answer
