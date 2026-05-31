import { motion } from "framer-motion";
import { Paperclip } from "lucide-react";
import { useRef } from "react";
import { ACCEPTED_UPLOAD_TYPES } from "../types";

const spring = { type: "spring" as const, stiffness: 300, damping: 30 };

type FileUploadButtonProps = {
  onFiles: (files: FileList) => void;
  disabled?: boolean;
  uploading?: boolean;
};

export function FileUploadButton({
  onFiles,
  disabled = false,
  uploading = false,
}: FileUploadButtonProps) {
  const inputRef = useRef<HTMLInputElement>(null);

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED_UPLOAD_TYPES}
        multiple
        className="hidden"
        onChange={(e) => {
          if (e.target.files?.length) {
            onFiles(e.target.files);
            e.target.value = "";
          }
        }}
      />
      <motion.button
        type="button"
        whileTap={{ scale: 0.96 }}
        transition={spring}
        disabled={disabled || uploading}
        onClick={() => inputRef.current?.click()}
        className="mb-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-label-secondary disabled:opacity-40"
        aria-label="Upload documents"
        title="Upload .txt, .md, or .pdf"
      >
        <Paperclip
          className={`h-5 w-5 ${uploading ? "animate-pulse text-accent" : ""}`}
          strokeWidth={2}
        />
      </motion.button>
    </>
  );
}
