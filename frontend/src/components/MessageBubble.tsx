import { motion } from "framer-motion";
import type { Message, Source } from "../types";
import { SourcePills } from "./SourcePills";

const spring = { type: "spring" as const, stiffness: 300, damping: 30 };

type MessageBubbleProps = {
  message: Message;
  onSourceSelect: (source: Source) => void;
};

export function MessageBubble({ message, onSourceSelect }: MessageBubbleProps) {
  const isUser = message.role === "user";

  return (
    <motion.div
      layout
      initial={{ opacity: 0, scale: 0.96, y: 8 }}
      animate={{ opacity: 1, scale: 1, y: 0 }}
      transition={spring}
      className={`flex w-full ${isUser ? "justify-end" : "justify-start"}`}
    >
      <div
        className={`max-w-[min(100%,34rem)] ${
          isUser ? "rounded-ios rounded-br-md" : "rounded-ios rounded-bl-md"
        }`}
      >
        {isUser ? (
          <div
            className="rounded-ios rounded-br-md px-4 py-3 text-[17px] leading-relaxed text-white shadow-ios dark:shadow-ios-dark"
            style={{ backgroundColor: "var(--accent)" }}
          >
            <p className="whitespace-pre-wrap">{message.content}</p>
          </div>
        ) : (
          <div className="frosted rounded-ios rounded-bl-md px-4 py-3 shadow-ios dark:shadow-ios-dark">
            <p className="whitespace-pre-wrap text-[17px] leading-relaxed text-label">
              {message.content}
              {message.streaming && (
                <span
                  className="caret-blink ml-0.5 inline-block h-[1.1em] w-[2px] translate-y-[2px] rounded-full bg-accent align-middle"
                  aria-hidden
                />
              )}
            </p>
            {!message.streaming && message.sources && message.sources.length > 0 && (
              <SourcePills sources={message.sources} onSelect={onSourceSelect} />
            )}
          </div>
        )}
      </div>
    </motion.div>
  );
}
