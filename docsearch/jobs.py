"""Upload job tracking (in-memory + jobs.json persistence)."""

from __future__ import annotations

import json
import threading
import uuid
from pathlib import Path
from typing import Any


class JobStore:
    """Thread-safe job registry mirrored to disk."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self._jobs: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.is_file():
            return
        with open(self.path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            self._jobs = data

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._jobs, f, indent=2)
        tmp.replace(self.path)

    def create(self, filename: str, stored_name: str) -> dict[str, Any]:
        job_id = str(uuid.uuid4())
        job = {
            "job_id": job_id,
            "filename": filename,
            "stored_path": stored_name,
            "status": "queued",
            "chunks": 0,
            "error": None,
        }
        with self._lock:
            self._jobs[job_id] = job
            self._save()
        return dict(job)

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None

    def list_all(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(j) for j in self._jobs.values()]

    def update(self, job_id: str, **fields: Any) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            job.update(fields)
            self._save()
            return dict(job)

    def delete(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.pop(job_id, None)
            if job is None:
                return None
            self._save()
            return dict(job)
