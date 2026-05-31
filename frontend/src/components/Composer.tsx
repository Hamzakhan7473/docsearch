import { motion } from "framer-motion";
import { ArrowUp, Square } from "lucide-react";
import { useCallback, useEffect, useRef, type ReactNode } from "react";
import { FileUploadButton } from "./FileUploadButton";

const spring = { type: "spring" as const, stiffness: 300, damping: 30 };
const MAX_LINES = 5;
const LINE_HEIGHT = 24;

type ComposerProps = {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  onStop: () => void;
  isStreaming: boolean;
  disabled?: boolean;
  onUpload?: (files: FileList) => void;
  uploading?: boolean;
  leading?: ReactNode;
};

export function Composer({
  value,
  onChange,
  onSend,
  onStop,
  isStreaming,
  disabled = false,
  onUpload,
  uploading = false,
  leading,
}: ComposerProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const resize = useCallback(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    const max = LINE_HEIGHT * MAX_LINES;
    el.style.height = `${Math.min(el.scrollHeight, max)}px`;
  }, []);

  useEffect(() => {
    resize();
  }, [value, resize]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (!disabled && !isStreaming && value.trim()) onSend();
    }
  };

  const canSend = value.trim().length > 0 && !disabled && !isStreaming;

  return (
    <div className="safe-bottom border-t border-separator/80 bg-canvas/80 px-4 pb-3 pt-3 backdrop-blur-xl">
      <div className="mx-auto flex max-w-chat items-end gap-2">
        {leading ??
          (onUpload ? (
            <FileUploadButton
              onFiles={onUpload}
              disabled={disabled}
              uploading={uploading}
            />
          ) : null)}
        <div className="frosted flex min-h-[48px] flex-1 items-end rounded-pill px-3 py-2 shadow-ios dark:shadow-ios-dark sm:px-4">
          <textarea
            ref={textareaRef}
            rows={1}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Message"
            disabled={disabled || isStreaming}
            className="max-h-[120px] min-h-[24px] w-full resize-none bg-transparent py-1 text-[17px] leading-[24px] text-label placeholder:text-label-secondary focus:outline-none disabled:opacity-60"
            aria-label="Message"
          />
        </div>
        <motion.button
          type="button"
          whileTap={{ scale: 0.96 }}
          transition={spring}
          onClick={isStreaming ? onStop : onSend}
          disabled={!isStreaming && !canSend}
          className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full text-white shadow-ios disabled:opacity-40 dark:shadow-ios-dark"
          style={{ backgroundColor: "var(--accent)" }}
          aria-label={isStreaming ? "Stop" : "Send"}
        >
          <motion.div
            key={isStreaming ? "stop" : "send"}
            initial={{ scale: 0.6, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={spring}
          >
            {isStreaming ? (
              <Square className="h-5 w-5 fill-current" strokeWidth={0} />
            ) : (
              <ArrowUp className="h-5 w-5" strokeWidth={2.5} />
            )}
          </motion.div>
        </motion.button>
      </div>
    </div>
  );
}
