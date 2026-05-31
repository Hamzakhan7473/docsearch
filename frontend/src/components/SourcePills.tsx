import { motion } from "framer-motion";
import { FileText } from "lucide-react";
import type { Source } from "../types";

const spring = { type: "spring" as const, stiffness: 300, damping: 30 };

type SourcePillsProps = {
  sources: Source[];
  onSelect: (source: Source) => void;
};

function basename(path: string) {
  const parts = path.split(/[/\\]/);
  return parts[parts.length - 1] || path;
}

export function SourcePills({ sources, onSelect }: SourcePillsProps) {
  if (sources.length === 0) return null;

  return (
    <div className="mt-3 -mx-1">
      <p className="mb-2 px-1 text-[13px] font-medium text-label-secondary">
        Sources
      </p>
      <div className="flex gap-2 overflow-x-auto hide-scrollbar px-1 pb-1">
        {sources.map((source) => (
          <motion.button
            key={source.path}
            type="button"
            whileTap={{ scale: 0.96 }}
            transition={spring}
            onClick={() => onSelect(source)}
            className="frosted flex shrink-0 items-center gap-2 rounded-pill px-4 py-2 text-[15px] font-medium text-label shadow-ios dark:shadow-ios-dark"
          >
            <FileText className="h-4 w-4 text-accent" strokeWidth={2} />
            <span className="max-w-[180px] truncate">{basename(source.path)}</span>
          </motion.button>
        ))}
      </div>
    </div>
  );
}
