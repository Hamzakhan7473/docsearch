import { AnimatePresence } from "framer-motion";
import { motion } from "framer-motion";
import { useEffect, useRef } from "react";
import type { Message, Source } from "../types";
import { EXAMPLE_QUESTIONS } from "../types";
import { MessageBubble } from "./MessageBubble";

const spring = { type: "spring" as const, stiffness: 300, damping: 30 };

type MessageListProps = {
  messages: Message[];
  onSourceSelect: (source: Source) => void;
  onExampleSelect: (question: string) => void;
};

export function MessageList({
  messages,
  onSourceSelect,
  onExampleSelect,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  if (messages.length === 0) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center px-6 py-16 text-center">
        <motion.div
          initial={{ opacity: 0, y: 12, scale: 0.98 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={spring}
          className="max-w-md"
        >
          <h2 className="text-[28px] font-semibold tracking-tight text-label">
            Ask your documents
          </h2>
          <p className="mt-3 text-[17px] leading-relaxed text-label-secondary">
            Fully local retrieval with TurboQuant — private, fast, and offline.
          </p>
          <div className="mt-8 flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:justify-center">
            {EXAMPLE_QUESTIONS.map((q) => (
              <motion.button
                key={q}
                type="button"
                whileTap={{ scale: 0.96 }}
                transition={spring}
                onClick={() => onExampleSelect(q)}
                className="frosted rounded-pill px-4 py-2.5 text-left text-[15px] font-medium text-label shadow-ios dark:shadow-ios-dark sm:text-center"
              >
                {q}
              </motion.button>
            ))}
          </div>
        </motion.div>
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col gap-4 px-4 py-4">
      <AnimatePresence initial={false}>
        {messages.map((message) => (
          <MessageBubble
            key={message.id}
            message={message}
            onSourceSelect={onSourceSelect}
          />
        ))}
      </AnimatePresence>
      <div ref={bottomRef} className="h-1 shrink-0" aria-hidden />
    </div>
  );
}
