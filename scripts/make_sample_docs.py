#!/usr/bin/env python3
"""Write five sample .txt files into ./sample_docs for a quick smoke test."""

from pathlib import Path

SAMPLES: dict[str, str] = {
    "vector_quantization.txt": """\
Vector quantization compresses high-dimensional embedding vectors by replacing
each coordinate with a small code from a finite alphabet. Instead of storing
32-bit floats, the index keeps compact codes and reconstructs approximate vectors
at search time.

TurboQuant is a data-oblivious quantizer: it does not need a training pass over
your corpus. You add vectors online and search immediately. At 4 bits per
dimension, storage is eight times smaller than a naive float32 index while
preserving strong recall for semantic retrieval.

Researchers use quantization when embedding collections grow to millions of
chunks and RAM becomes the bottleneck. The tradeoff is approximate distance
scores, but for RAG and document search the ranking quality often stays
competitive with full-precision baselines.
""",
    "semantic_search.txt": """\
Semantic search matches queries by meaning rather than exact keywords. Two
sentences can share no words in common yet describe the same idea; a good
embedding model maps them close together in vector space.

A typical pipeline embeds every document chunk once, stores the vectors in an
index, and at query time embeds the user question. Nearest-neighbor lookup returns
the most relevant passages. This works well for FAQs, wikis, support tickets,
and personal note archives.

Unlike lexical search, semantic search handles paraphrases and synonyms naturally.
It struggles when users need precise identifiers such as error codes or SKUs;
hybrid systems often combine BM25 with dense retrieval.
""",
    "turbovec_overview.txt": """\
TurboVec is a Rust vector index with Python bindings, built on the TurboQuant
algorithm from Google Research. It targets RAG workloads where you want fast
approximate nearest-neighbor search on quantized embeddings.

The Python API is small: create a TurboQuantIndex with dimension and bit width,
call add() with a float32 matrix, then search() with a query vector. Indices
persist to disk with write() and load(). No external vector database service is
required.

docsearch wires TurboVec to local sentence-transformers embeddings so you can
index a folder of files and search from the command line without cloud access.
""",
    "embeddings_local.txt": """\
Local embedding models run entirely on your CPU or GPU. sentence-transformers
downloads weights once from Hugging Face, then inference happens offline. Popular
choices for English retrieval include BGE, E5, and MiniLM families.

BGE-base-en-v1.5 produces 768-dimensional vectors and expects a short instruction
prefix on queries for asymmetric retrieval. Document passages are embedded as-is;
only the query string is prefixed before encoding.

Keeping embeddings local is important for regulated environments, air-gapped
networks, and personal knowledge bases where documents must not leave the machine.
""",
    "building_an_index.txt": """\
Building a semantic index starts with collecting raw documents. Plain text and
Markdown read directly; PDFs need text extraction per page. Long files are split
into overlapping chunks so each vector covers a focused passage.

Each chunk is embedded in batches for throughput, then appended to the vector
index alongside metadata: source path, chunk id, and the original text. When
the ingest finishes, you save the index and metadata to a data directory.

Searching reloads the index, embeds the query with the same model settings, and
returns the top-k chunks by cosine similarity in quantized space. Snippets help
you judge relevance before opening the full file.
""",
}


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    out_dir = root / "sample_docs"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.txt"):
        old.unlink()

    for name, body in SAMPLES.items():
        path = out_dir / name
        path.write_text(body.strip() + "\n", encoding="utf-8")
        print(f"Wrote {path.relative_to(root)}")

    print(f"\nDone — {len(SAMPLES)} files in {out_dir.relative_to(root)}/")
    print('Try: python -m docsearch.cli ingest ./sample_docs')
    print('     python -m docsearch.cli search "what is vector quantization"')


if __name__ == "__main__":
    main()
