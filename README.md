# docsearch

**docsearch** is a fully local, air-gapped semantic search tool for folders of documents. Embeddings run on your machine with [sentence-transformers](https://www.sbert.net/); vectors are indexed with [turbovec](https://github.com/RyanCodrai/turbovec) using Google’s **TurboQuant** compression—no cloud APIs, no API keys, no data leaving the box.

At 4-bit quantization, vector storage is **8× smaller than float32** (4 bytes per dimension vs ½ byte per dimension).

## Install

```bash
cd docsearch
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```

For RAG mode you also need the LangChain integrations (included in `requirements.txt`):

```bash
pip install "turbovec[langchain]" langchain langchain-huggingface langchain-community
```

The embedding model (`BAAI/bge-base-en-v1.5`) downloads once on first run, then stays cached locally.

## Quick start

Generate sample documents, build an index, and search:

```bash
python scripts/make_sample_docs.py
python -m docsearch.cli ingest ./sample_docs
python -m docsearch.cli search "what is vector quantization"
```

## Usage

### `ingest`

Chunk every supported file under a folder (`.txt`, `.md`, `.pdf`), embed with BGE, and write a TurboVec index to disk.

```bash
python -m docsearch.cli ingest ./mydocs
python -m docsearch.cli ingest ./mydocs --bit-width 4 --data-dir ./.docsearch
```

| Option | Default | Description |
|--------|---------|-------------|
| `--bit-width` | `4` | TurboQuant bits per dimension (2 or 4) |
| `--data-dir` | `./.docsearch` | Output directory (`index.tq`, `meta.json`, `config.json`) |

After ingest you’ll see a summary: files processed, chunks indexed, float32 size vs TurboVec size, and compression ratio.

### `search`

Load the index, embed your query, and print ranked hits (score, source path, ~200-character snippet).

```bash
python -m docsearch.cli search "my question"
python -m docsearch.cli search "my question" --k 5 --data-dir ./.docsearch
```

| Option | Default | Description |
|--------|---------|-------------|
| `--k` | `5` | Number of results |
| `--data-dir` | `./.docsearch` | Index directory |

### `ask` (RAG)

Retrieve chunks with turbovec’s **LangChain** `TurboQuantVectorStore`, then answer with a **local Ollama** LLM—still fully on your machine.

```bash
python -m docsearch.cli ask "what is vector quantization"
python -m docsearch.cli ask "how does TurboQuant work?" --folder ./sample_docs --k 5 --model llama3.1
```

| Option | Default | Description |
|--------|---------|-------------|
| `--folder` | `./sample_docs` | Documents to index |
| `--k` | `5` | Chunks passed to the LLM |
| `--model` | `llama3.1` | Ollama model name |
| `--data-dir` | `./.docsearch_rag` | Persisted LangChain store (`dump` / `load`) |

The vector store is written to `--data-dir` on first run (`index.tvim` + `docstore.json`) and reloaded when the source folder is unchanged—no re-embedding unless files change.

**Ollama (offline LLM):** start the server and pull a model before using `ask`:

```bash
ollama serve
ollama pull llama3.1
```

With embeddings (sentence-transformers), vectors (turbovec), and generation (Ollama) all local, you have a **100% offline RAG stack**.

### HTTP API (SSE streaming)

Run the FastAPI server (builds the RAG store once at startup):

```bash
export DOCSEARCH_FOLDER=./sample_docs   # optional, default ./mydocs
make serve
# -> uvicorn docsearch.server:app --reload on http://0.0.0.0:8000
```

| Endpoint | Description |
|----------|-------------|
| `GET /api/health` | `{status, chunks_indexed, model, folder}` |
| `POST /api/ask` | Body `{"question": "...", "k": 5}` → SSE stream |
| `POST /api/files` | Multipart upload (`.txt`, `.md`, `.pdf`) → background ingest |
| `GET /api/files` | List upload jobs `{filename, status, chunks}` |
| `GET /api/files/{job_id}` | Poll a single job |
| `DELETE /api/files/{job_id}` | Remove file and **rebuild index** from remaining chunks (O(n)) |

SSE events: `sources` (paths + snippets), then `token` (each LLM token), then `done`. CORS is enabled for `http://localhost:5173` (Vite). If a `static/` directory with `index.html` exists, it is served at `/` for single-process prod.

```bash
curl -N -X POST http://localhost:8000/api/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"what is vector quantization?"}'
```

### Web UI (Vite + React)

iOS-style chat interface with live SSE token streaming, source pills, and bottom-sheet snippets.

```bash
# Terminal 1 — API (index built at startup)
export DOCSEARCH_FOLDER=./sample_docs
make serve

# Terminal 2 — frontend (proxies /api → :8000)
make web
# open http://localhost:5173
```

Production (single process):

```bash
make web-build   # writes to docsearch/static/
make serve       # FastAPI serves the built UI at /
```

Customize the accent color in `frontend/src/index.css` (`--accent`, default iOS blue `#0A84FF`).

### File uploads

```bash
curl -F "files=@./sample_docs/notes.txt" http://localhost:8000/api/files
curl http://localhost:8000/api/files
curl http://localhost:8000/api/files/<job_id>
```

Uploads are saved under `./.docsearch/uploads/`, chunked and embedded in the background, then appended to the shared `IndexStore` (`index.tq` + `meta.json`). `/api/ask` searches this same index.

| Env | Default | Meaning |
|-----|---------|---------|
| `DOCSEARCH_DATA_DIR` | `./.docsearch` | Index + uploads + `jobs.json` |
| `DOCSEARCH_MAX_MB` | `25` | Max upload size per file |

**Delete is O(n):** `DELETE /api/files/{job_id}` removes metadata for that file and rebuilds the turbovec index by re-embedding all remaining chunk texts (no per-row delete in the basic TurboQuant API).

## Project layout

```
docsearch/
  requirements.txt
  scripts/
    make_sample_docs.py
  sample_docs/          # created by the script
  docsearch/
    embedder.py
    chunker.py
    index_store.py
    rag.py
    cli.py
    server.py
  frontend/             # Vite + React UI
    src/
      App.tsx
      components/
      hooks/
  static/               # produced by make web-build
```

## How it works

1. **chunker** — walks the folder, reads text (PDF via pypdf), splits into overlapping word windows.
2. **embedder** — encodes chunks with BGE-base-en-v1.5 (768-dim); queries get the BGE search instruction prefix.
3. **index_store** — adds float32 embeddings to `TurboQuantIndex`, keeps parallel JSON metadata, saves under `--data-dir`.
4. **search** — embeds the query, runs turbovec nearest-neighbor search, maps row indices back to chunk text.
5. **rag** — same chunks via `TurboQuantVectorStore.as_retriever()`, then an LCEL chain with `ChatOllama` cites source paths from metadata.
