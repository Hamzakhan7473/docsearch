import { AnimatePresence, motion, useDragControls, type PanInfo } from "framer-motion";
import { X } from "lucide-react";
import { useEffect } from "react";
import type { Source } from "../types";

const spring = { type: "spring" as const, stiffness: 300, damping: 30 };

type BottomSheetProps = {
  source: Source | null;
  onClose: () => void;
};

export function BottomSheet({ source, onClose }: BottomSheetProps) {
  const dragControls = useDragControls();

  useEffect(() => {
    if (!source) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [source, onClose]);

  const handleDragEnd = (_: unknown, info: PanInfo) => {
    if (info.offset.y > 120 || info.velocity.y > 400) onClose();
  };

  return (
    <AnimatePresence>
      {source && (
        <>
          <motion.button
            type="button"
            aria-label="Dismiss"
            className="fixed inset-0 z-40 bg-black/25 backdrop-blur-[2px]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={spring}
            onClick={onClose}
          />
          <motion.div
            className="fixed inset-x-0 bottom-0 z-50 mx-auto max-w-chat px-4 safe-bottom"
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
            <div className="frosted-elevated overflow-hidden rounded-sheet shadow-sheet">
              <div
                className="flex cursor-grab justify-center py-3 active:cursor-grabbing"
                onPointerDown={(e) => dragControls.start(e)}
              >
                <div className="h-1 w-10 rounded-full bg-label-secondary/40" />
              </div>
              <div className="px-5 pb-6 pt-1">
                <div className="mb-4 flex items-start justify-between gap-3">
                  <div>
                    <p className="text-[13px] font-medium uppercase tracking-wide text-label-secondary">
                      Source
                    </p>
                    <h2 className="mt-1 text-[20px] font-semibold leading-tight text-label">
                      {source.path}
                    </h2>
                  </div>
                  <motion.button
                    type="button"
                    whileTap={{ scale: 0.92 }}
                    transition={spring}
                    onClick={onClose}
                    className="frosted flex h-9 w-9 shrink-0 items-center justify-center rounded-full"
                    aria-label="Close"
                  >
                    <X className="h-4 w-4 text-label-secondary" />
                  </motion.button>
                </div>
                <p className="whitespace-pre-wrap text-[17px] leading-relaxed text-label-secondary">
                  {source.snippet}
                </p>
              </div>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
