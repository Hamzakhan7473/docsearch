"""Click CLI: ingest documents and run semantic search."""

from __future__ import annotations

from pathlib import Path

import click

from docsearch.chunker import iter_documents
from docsearch.embedder import Embedder
from docsearch.index_store import IndexStore

BATCH_SIZE = 64
DEFAULT_DATA_DIR = "./.docsearch"
DEFAULT_RAG_DIR = "./.docsearch_rag"
DEFAULT_ASK_FOLDER = "./sample_docs"
SNIPPET_LEN = 200


def _format_bytes(n: float) -> str:
    if n < 1024:
        return f"{n:.0f} B"
    if n < 1024**2:
        return f"{n / 1024:.1f} KB"
    if n < 1024**3:
        return f"{n / 1024**2:.2f} MB"
    return f"{n / 1024**3:.2f} GB"


def _snippet(text: str, max_len: int = SNIPPET_LEN) -> str:
    one_line = " ".join(text.split())
    if len(one_line) <= max_len:
        return one_line
    return one_line[: max_len - 1] + "…"


@click.group()
@click.version_option(package_name="docsearch")
def main() -> None:
    """Fully local semantic search over a folder of documents."""


@main.command("ingest")
@click.argument("folder", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("--bit-width", default=4, show_default=True, type=click.IntRange(2, 8))
@click.option(
    "--data-dir",
    default=DEFAULT_DATA_DIR,
    show_default=True,
    type=click.Path(file_okay=False, path_type=Path),
    help="Directory for index.tq, meta.json, and config.json",
)
def ingest(folder: Path, bit_width: int, data_dir: Path) -> None:
    """Chunk documents, embed in batches, and build a local TurboVec index."""
    folder = folder.resolve()
    data_dir = data_dir.expanduser().resolve()

    click.echo(f"Scanning {folder} …")
    chunks = list(iter_documents(folder))
    if not chunks:
        raise click.ClickException("No chunks produced from folder.")

    files_processed = len({c["path"] for c in chunks})
    embedder = Embedder()
    store = IndexStore(dim=embedder.dim, bit_width=bit_width, data_dir=data_dir)

    click.echo(f"Embedding and indexing {len(chunks)} chunks (batch size {BATCH_SIZE}) …")
    with click.progressbar(length=len(chunks), label="Ingesting") as bar:
        for start in range(0, len(chunks), BATCH_SIZE):
            batch = chunks[start : start + BATCH_SIZE]
            texts = [c["text"] for c in batch]
            vectors = embedder.embed_documents(texts, batch_size=BATCH_SIZE, show_progress=False)
            store.add(vectors, batch)
            bar.update(len(batch))

    store.save()

    count = store.count
    dim = store.dim
    fp32_bytes = count * dim * 4
    turbo_bytes = count * dim * bit_width / 8
    ratio = fp32_bytes / turbo_bytes if turbo_bytes else 0.0

    click.echo()
    click.echo("Ingest complete")
    click.echo(f"  Files processed:  {files_processed}")
    click.echo(f"  Chunks indexed:   {count}")
    click.echo(f"  Data directory:   {data_dir}")
    click.echo(f"  FP32 size:        {_format_bytes(fp32_bytes)}  ({count} × {dim} × 4 bytes)")
    click.echo(
        f"  TurboVec size:    {_format_bytes(turbo_bytes)}  "
        f"({count} × {dim} × {bit_width}/8 bytes)"
    )
    click.echo(f"  Compression:      {ratio:.1f}× smaller than float32")


@main.command("search")
@click.argument("query")
@click.option("-k", "--k", default=5, show_default=True, help="Number of results")
@click.option(
    "--data-dir",
    default=DEFAULT_DATA_DIR,
    show_default=True,
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    help="Directory containing index.tq",
)
def search(query: str, k: int, data_dir: Path) -> None:
    """Search the local index for QUERY."""
    data_dir = data_dir.expanduser().resolve()
    if not IndexStore.exists_at(data_dir):
        raise click.ClickException(
            f"No index in {data_dir}. Run: python -m docsearch.cli ingest <folder>"
        )

    store = IndexStore.load(data_dir)
    embedder = Embedder()
    if embedder.dim != store.dim:
        raise click.ClickException(
            f"Embedder dim {embedder.dim} does not match index dim {store.dim}"
        )

    qvec = embedder.embed_query(query)
    hits = store.search(qvec, k=k)

    if not hits:
        click.echo("No results.")
        return

    for rank, hit in enumerate(hits, start=1):
        click.echo()
        click.secho(
            f"{rank}. score={hit['score']:.4f}  {hit['path']}",
            fg="green",
            bold=True,
        )
        click.echo(f"   {_snippet(hit['text'])}")


@main.command("ask")
@click.argument("query")
@click.option(
    "--folder",
    default=DEFAULT_ASK_FOLDER,
    show_default=True,
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    help="Document folder to index for RAG",
)
@click.option("-k", "--k", default=5, show_default=True, help="Chunks to retrieve")
@click.option(
    "--model",
    default="llama3.1",
    show_default=True,
    help="Ollama model name (local)",
)
@click.option(
    "--data-dir",
    default=DEFAULT_RAG_DIR,
    show_default=True,
    type=click.Path(file_okay=False, path_type=Path),
    help="TurboQuantVectorStore dump directory",
)
def ask(
    query: str,
    folder: Path,
    k: int,
    model: str,
    data_dir: Path,
) -> None:
    """RAG over a folder: retrieve with turbovec LangChain store, answer with Ollama."""
    try:
        from docsearch.rag import build_chain, build_store
    except ImportError as exc:
        raise click.ClickException(str(exc)) from exc

    folder = folder.resolve()
    data_dir = data_dir.expanduser().resolve()

    click.echo(f"Loading vector store from {folder} …")
    try:
        store = build_store(folder, data_dir=data_dir)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(f"Running RAG with Ollama model {model!r} …")
    try:
        answer_fn = build_chain(store, k=k, llm_model=model)
        result = answer_fn(query)
    except Exception as exc:
        raise click.ClickException(
            f"RAG failed: {exc}\n"
            "Ensure Ollama is running (ollama serve) and the model is pulled "
            f"(ollama pull {model})."
        ) from exc

    click.echo()
    click.echo(result["answer"])
    click.echo()
    click.secho("Sources:", bold=True)
    for path in result["sources"]:
        click.echo(f"  - {path}")


if __name__ == "__main__":
    main()
