import { AnimatePresence, motion, useDragControls, type PanInfo } from "framer-motion";
import { CheckCircle2, FileText, Loader2, Trash2, X, XCircle } from "lucide-react";
import { useEffect } from "react";
import type { FileJob } from "../types";

const spring = { type: "spring" as const, stiffness: 300, damping: 30 };

type UploadsSheetProps = {
  open: boolean;
  files: FileJob[];
  onClose: () => void;
  onDelete: (jobId: string) => void;
  onUploadClick: () => void;
};

function StatusIcon({ status }: { status: string }) {
  if (status === "indexed") {
    return <CheckCircle2 className="h-5 w-5 text-emerald-500" />;
  }
  if (status === "error") {
    return <XCircle className="h-5 w-5 text-red-500" />;
  }
  return <Loader2 className="h-5 w-5 animate-spin text-accent" />;
}

export function UploadsSheet({
  open,
  files,
  onClose,
  onDelete,
  onUploadClick,
}: UploadsSheetProps) {
  const dragControls = useDragControls();

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const handleDragEnd = (_: unknown, info: PanInfo) => {
    if (info.offset.y > 100 || info.velocity.y > 400) onClose();
  };

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.button
            type="button"
            aria-label="Dismiss"
            className="fixed inset-0 z-40 bg-black/25 backdrop-blur-[2px]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />
          <motion.div
            className="fixed inset-x-0 bottom-0 z-50 mx-auto max-h-[70dvh] max-w-chat px-4 safe-bottom"
            initial={{ y: "100%" }}
            animate={{ y: 0 }}
            exit={{ y: "100%" }}
            transition={spring}
            drag="y"
            dragControls={dragControls}
            dragConstraints={{ top: 0, bottom: 0 }}
            dragElastic={{ top: 0, bottom: 0.35 }}
            onDragEnd={handleDragEnd}
          >
            <div className="frosted-elevated flex max-h-[70dvh] flex-col overflow-hidden rounded-sheet shadow-sheet">
              <div
                className="flex cursor-grab justify-center py-3 active:cursor-grabbing"
                onPointerDown={(e) => dragControls.start(e)}
              >
                <div className="h-1 w-10 rounded-full bg-label-secondary/40" />
              </div>

              <div className="flex items-center justify-between border-b border-separator px-5 pb-3">
                <div>
                  <h2 className="text-[20px] font-semibold text-label">Documents</h2>
                  <p className="text-[13px] text-label-secondary">
                    .txt, .md, .pdf — indexed locally
                  </p>
                </div>
                <div className="flex gap-2">
                  <motion.button
                    type="button"
                    whileTap={{ scale: 0.96 }}
                    transition={spring}
                    onClick={onUploadClick}
                    className="rounded-pill px-4 py-2 text-[15px] font-semibold text-white"
                    style={{ backgroundColor: "var(--accent)" }}
                  >
                    Add files
                  </motion.button>
                  <motion.button
                    type="button"
                    whileTap={{ scale: 0.92 }}
                    transition={spring}
                    onClick={onClose}
                    className="frosted flex h-9 w-9 items-center justify-center rounded-full"
                    aria-label="Close"
                  >
                    <X className="h-4 w-4 text-label-secondary" />
                  </motion.button>
                </div>
              </div>

              <ul className="flex-1 overflow-y-auto px-3 py-2">
                {files.length === 0 ? (
                  <li className="px-3 py-10 text-center text-[15px] text-label-secondary">
                    No uploads yet. Tap &ldquo;Add files&rdquo; to ingest documents.
                  </li>
                ) : (
                  files.map((file) => (
                    <motion.li
                      key={file.job_id}
                      layout
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="mb-2 flex items-center gap-3 rounded-ios px-3 py-3 last:mb-0 hover:bg-black/[0.03] dark:hover:bg-white/[0.04]"
                    >
                      <FileText className="h-5 w-5 shrink-0 text-accent" />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-[15px] font-medium text-label">
                          {file.filename}
                        </p>
                        <p className="text-[13px] text-label-secondary">
                          {file.status === "indexed"
                            ? `${file.chunks} chunk${file.chunks === 1 ? "" : "s"}`
                            : file.status === "error"
                              ? file.error ?? "Failed"
                              : file.status === "processing"
                                ? "Processing…"
                                : "Queued…"}
                        </p>
                      </div>
                      <StatusIcon status={file.status} />
                      {(file.status === "indexed" || file.status === "error") && (
                        <motion.button
                          type="button"
                          whileTap={{ scale: 0.92 }}
                          transition={spring}
                          onClick={() => onDelete(file.job_id)}
                          className="frosted flex h-8 w-8 items-center justify-center rounded-full"
                          aria-label={`Remove ${file.filename}`}
                        >
                          <Trash2 className="h-4 w-4 text-label-secondary" />
                        </motion.button>
                      )}
                    </motion.li>
                  ))
                )}
              </ul>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
