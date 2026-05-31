"""FastAPI server: RAG over HTTP with SSE token streaming and file uploads."""

from __future__ import annotations

import json
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import aiofiles
from fastapi import (
    BackgroundTasks,
    FastAPI,
    File,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from docsearch.embedder import Embedder
from docsearch.index_store import IndexStore
from docsearch.ingest_worker import (
    delete_uploaded_file,
    ingest_uploaded_file,
)
from docsearch.jobs import JobStore
from docsearch.rag import (
    astream_answer,
    build_runtime,
    hits_to_context,
    sources_from_hits,
)

DEFAULT_FOLDER = "./mydocs"
DEFAULT_DATA_DIR = "./.docsearch"
DEFAULT_LLM = "llama3.1"
DEFAULT_K = 5
DEFAULT_MAX_MB = 25
ALLOWED_EXTENSIONS = frozenset({".txt", ".md", ".pdf"})
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://localhost:5175",
    "http://localhost:5176",
]


def _resolve_static_dir() -> Path | None:
    candidates = [
        Path(__file__).resolve().parent.parent / "static",
        Path(__file__).resolve().parent / "static",
        Path("static"),
    ]
    for path in candidates:
        if (path / "index.html").is_file():
            return path.resolve()
    return None


def _max_upload_bytes() -> int:
    return int(os.environ.get("DOCSEARCH_MAX_MB", str(DEFAULT_MAX_MB))) * 1024 * 1024


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    k: int | None = Field(default=None, ge=1, le=50)


@asynccontextmanager
async def lifespan(app: FastAPI):
    folder = os.environ.get("DOCSEARCH_FOLDER", DEFAULT_FOLDER)
    data_dir = Path(os.environ.get("DOCSEARCH_DATA_DIR", DEFAULT_DATA_DIR)).expanduser()
    llm_model = os.environ.get("DOCSEARCH_LLM_MODEL", DEFAULT_LLM)
    default_k = int(os.environ.get("DOCSEARCH_K", str(DEFAULT_K)))

    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "uploads").mkdir(parents=True, exist_ok=True)

    index_store = IndexStore.load_or_create(data_dir)
    embedder = Embedder()
    job_store = JobStore(data_dir / "jobs.json")
    runtime = build_runtime(store=None, k=default_k, llm_model=llm_model)  # LLM only for /api/ask

    app.state.index_store = index_store
    app.state.embedder = embedder
    app.state.job_store = job_store
    app.state.runtime = runtime
    app.state.data_dir = data_dir
    app.state.uploads_dir = data_dir / "uploads"
    app.state.folder = str(Path(folder).resolve())
    app.state.default_k = default_k
    yield


app = FastAPI(title="docsearch", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health(request: Request) -> dict[str, Any]:
    index_store: IndexStore = request.app.state.index_store
    runtime = request.app.state.runtime
    return {
        "status": "ok",
        "chunks_indexed": index_store.count,
        "model": runtime.llm_model,
        "folder": request.app.state.folder,
        "uploads_pending": sum(
            1
            for j in request.app.state.job_store.list_all()
            if j["status"] in ("queued", "processing")
        ),
    }


@app.post("/api/ask")
async def ask(body: AskRequest, request: Request) -> EventSourceResponse:
    index_store: IndexStore = request.app.state.index_store
    embedder: Embedder = request.app.state.embedder
    runtime = request.app.state.runtime
    k = body.k if body.k is not None else request.app.state.default_k

    async def event_stream():
        try:
            qvec = embedder.embed_query(body.question)
            hits = index_store.search(qvec, k=k)
            payload = {"sources": sources_from_hits(hits)}
            yield {"event": "sources", "data": json.dumps(payload)}

            context = hits_to_context(hits)
            async for token in astream_answer(runtime, context, body.question):
                yield {"event": "token", "data": json.dumps({"token": token})}

            yield {"event": "done", "data": "{}"}
        except Exception as exc:
            yield {
                "event": "error",
                "data": json.dumps({"message": str(exc)}),
            }

    return EventSourceResponse(event_stream())


@app.post("/api/files")
async def upload_files(
    request: Request,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
) -> dict[str, Any]:
    if not files:
        raise HTTPException(status_code=400, detail="No files provided")

    max_bytes = _max_upload_bytes()
    uploads_dir: Path = request.app.state.uploads_dir
    data_dir: Path = request.app.state.data_dir
    job_store: JobStore = request.app.state.job_store
    created: list[dict[str, Any]] = []

    for upload in files:
        if not upload.filename:
            raise HTTPException(status_code=400, detail="Missing filename")

        suffix = Path(upload.filename).suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=415,
                detail=f"Unsupported type {suffix!r}. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
            )

        payload = await upload.read()
        if len(payload) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds {max_bytes // (1024 * 1024)} MB limit",
            )

        stored_name = f"uploads/{uuid.uuid4()}_{upload.filename}"
        dest = data_dir / stored_name
        dest.parent.mkdir(parents=True, exist_ok=True)

        async with aiofiles.open(dest, "wb") as f:
            await f.write(payload)

        job = job_store.create(upload.filename, stored_name)
        background_tasks.add_task(
            ingest_uploaded_file,
            job["job_id"],
            dest,
            index_store=request.app.state.index_store,
            job_store=job_store,
            embedder=request.app.state.embedder,
            filename=upload.filename,
            stored_path=stored_name,
        )
        created.append(job)

    return {"jobs": created}


@app.get("/api/files")
async def list_files(request: Request) -> dict[str, Any]:
    jobs = request.app.state.job_store.list_all()
    return {
        "files": [
            {
                "job_id": j["job_id"],
                "filename": j["filename"],
                "status": j["status"],
                "chunks": j.get("chunks", 0),
                "error": j.get("error"),
            }
            for j in jobs
        ]
    }


@app.get("/api/files/{job_id}")
async def get_file(job_id: str, request: Request) -> dict[str, Any]:
    job = request.app.state.job_store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": job["job_id"],
        "filename": job["filename"],
        "status": job["status"],
        "chunks": job.get("chunks", 0),
        "error": job.get("error"),
    }


@app.delete("/api/files/{job_id}")
async def remove_file(job_id: str, request: Request) -> dict[str, Any]:
    """
    Remove an uploaded file from the index.

    TurboQuantIndex has no per-row delete in the basic API, so this drops the
    file's metadata rows and rebuilds the index from all remaining chunks (O(n)
    re-embed over the kept corpus).
    """
    job = request.app.state.job_store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    delete_uploaded_file(
        job_id,
        index_store=request.app.state.index_store,
        job_store=request.app.state.job_store,
        embedder=request.app.state.embedder,
        data_dir=request.app.state.data_dir,
    )
    return {"job_id": job_id, "status": "deleted"}


_static_dir = _resolve_static_dir()
if _static_dir is not None:
    app.mount("/", StaticFiles(directory=str(_static_dir), html=True), name="static")
