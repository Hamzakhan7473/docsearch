import { useCallback, useEffect, useRef, useState } from "react";
import type { FileJob } from "../types";

const TERMINAL = new Set(["indexed", "error"]);

export function useFiles(onJobsFinished?: () => void) {
  const [files, setFiles] = useState<FileJob[]>([]);
  const [uploading, setUploading] = useState(false);
  const polling = useRef(new Set<string>());

  const refresh = useCallback(async () => {
    try {
      const res = await fetch("/api/files");
      if (!res.ok) return;
      const data = (await res.json()) as { files: FileJob[] };
      setFiles(data.files ?? []);
    } catch {
      /* ignore */
    }
  }, []);

  const pollJob = useCallback(
    async (jobId: string) => {
      if (polling.current.has(jobId)) return;
      polling.current.add(jobId);

      try {
        while (true) {
          await new Promise((r) => setTimeout(r, 800));
          const res = await fetch(`/api/files/${jobId}`);
          if (!res.ok) break;
          const job = (await res.json()) as FileJob;
          setFiles((prev) =>
            prev.map((f) => (f.job_id === jobId ? { ...f, ...job } : f))
          );
          if (TERMINAL.has(job.status)) {
            onJobsFinished?.();
            break;
          }
        }
      } finally {
        polling.current.delete(jobId);
      }
    },
    [onJobsFinished]
  );

  const upload = useCallback(
    async (fileList: FileList | File[]) => {
      const list = Array.from(fileList);
      if (list.length === 0) return;

      setUploading(true);
      try {
        const form = new FormData();
        for (const file of list) {
          form.append("files", file);
        }
        const res = await fetch("/api/files", { method: "POST", body: form });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(
            (err as { detail?: string }).detail ?? `Upload failed (${res.status})`
          );
        }
        const data = (await res.json()) as { jobs: FileJob[] };
        const jobs = data.jobs ?? [];
        setFiles((prev) => {
          const newIds = new Set(jobs.map((j) => j.job_id));
          return [...jobs, ...prev.filter((f) => !newIds.has(f.job_id))];
        });
        await Promise.all(jobs.map((j) => pollJob(j.job_id)));
        await refresh();
      } finally {
        setUploading(false);
      }
    },
    [pollJob, refresh]
  );

  const remove = useCallback(
    async (jobId: string) => {
      const res = await fetch(`/api/files/${jobId}`, { method: "DELETE" });
      if (!res.ok) {
        throw new Error(`Delete failed (${res.status})`);
      }
      setFiles((prev) => prev.filter((f) => f.job_id !== jobId));
      onJobsFinished?.();
    },
    [onJobsFinished]
  );

  useEffect(() => {
    refresh();
  }, [refresh]);

  const pendingCount = files.filter(
    (f) => f.status === "queued" || f.status === "processing"
  ).length;

  return {
    files,
    uploading,
    pendingCount,
    upload,
    remove,
    refresh,
  };
}
