import { motion, useScroll, useTransform } from "framer-motion";
import { FolderOpen } from "lucide-react";
import { useCallback, useRef, useState } from "react";
import { BottomSheet } from "./components/BottomSheet";
import { Composer } from "./components/Composer";
import { MessageList } from "./components/MessageList";
import { UploadsSheet } from "./components/UploadsSheet";
import { useAskStream } from "./hooks/useAskStream";
import { useFiles } from "./hooks/useFiles";
import { useHealth } from "./hooks/useHealth";
import type { Message, Source } from "./types";

const spring = { type: "spring" as const, stiffness: 300, damping: 30 };

function newId() {
  return crypto.randomUUID();
}

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [selectedSource, setSelectedSource] = useState<Source | null>(null);
  const [uploadsOpen, setUploadsOpen] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  const { health, online, refresh: refreshHealth } = useHealth();
  const { ask, stop, isStreaming } = useAskStream();
  const {
    files,
    uploading,
    pendingCount,
    upload,
    remove,
    refresh: refreshFiles,
  } = useFiles(refreshHealth);

  const { scrollY } = useScroll({ container: scrollRef });
  const largeTitleOpacity = useTransform(scrollY, [0, 48], [1, 0]);
  const compactTitleOpacity = useTransform(scrollY, [32, 72], [0, 1]);
  const headerBlur = useTransform(scrollY, [0, 24], [0, 12]);
  const headerBackdrop = useTransform(headerBlur, (v) => `blur(${v}px)`);

  const submit = useCallback(
    async (question: string) => {
      const trimmed = question.trim();
      if (!trimmed || isStreaming) return;

      const userId = newId();
      const assistantId = newId();

      setMessages((prev) => [
        ...prev,
        { id: userId, role: "user", content: trimmed },
        { id: assistantId, role: "assistant", content: "", streaming: true, sources: [] },
      ]);
      setInput("");

      await ask(trimmed, {
        onSources: (sources) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, sources } : m
            )
          );
        },
        onToken: (token) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, content: m.content + token } : m
            )
          );
        },
        onDone: () => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, streaming: false } : m
            )
          );
        },
        onError: (message) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? {
                    ...m,
                    content: m.content || `Something went wrong: ${message}`,
                    streaming: false,
                  }
                : m
            )
          );
        },
      });
    },
    [ask, isStreaming]
  );

  const handleSend = () => submit(input);

  const handleUpload = useCallback(
    async (fileList: FileList) => {
      try {
        await upload(fileList);
        setUploadsOpen(true);
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Upload failed";
        setMessages((prev) => [
          ...prev,
          {
            id: newId(),
            role: "assistant",
            content: `Upload failed: ${msg}`,
            streaming: false,
          },
        ]);
      }
    },
    [upload]
  );

  const handleDeleteFile = useCallback(
    async (jobId: string) => {
      try {
        await remove(jobId);
        await refreshHealth();
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Delete failed";
        alert(msg);
      }
    },
    [remove, refreshHealth]
  );

  return (
    <div className="flex h-[100dvh] flex-col bg-canvas">
      <motion.header
        className="sticky top-0 z-30 shrink-0 border-b border-separator/50 bg-canvas/70 safe-top"
        style={{ backdropFilter: headerBackdrop }}
      >
        <div className="mx-auto max-w-chat px-5 pb-2 pt-2">
          <div className="relative flex min-h-[52px] items-end justify-between">
            <div className="relative flex-1">
              <motion.h1
                style={{ opacity: largeTitleOpacity }}
                className="pointer-events-none absolute left-0 top-0 text-[34px] font-bold leading-tight tracking-tight text-label"
              >
                docsearch
              </motion.h1>
              <motion.div
                style={{ opacity: compactTitleOpacity }}
                className="flex h-[44px] items-center"
              >
                <span className="text-[17px] font-semibold text-label">docsearch</span>
              </motion.div>
            </div>
            <div className="flex items-center gap-2 pb-1">
              <motion.button
                type="button"
                whileTap={{ scale: 0.96 }}
                transition={spring}
                onClick={() => {
                  refreshFiles();
                  setUploadsOpen(true);
                }}
                className="relative frosted flex h-9 w-9 items-center justify-center rounded-full"
                aria-label="Documents"
                title="Uploaded documents"
              >
                <FolderOpen className="h-4 w-4 text-label" strokeWidth={2} />
                {(pendingCount > 0 || uploading) && (
                  <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-bold text-white">
                    {uploading ? "…" : pendingCount}
                  </span>
                )}
              </motion.button>
              <span
                className={`h-2 w-2 rounded-full ${
                  online ? "bg-emerald-500 shadow-[0_0_8px_rgba(52,211,153,0.6)]" : "bg-red-500/90"
                }`}
                title={online ? "Connected" : "Offline"}
              />
              {health && (
                <span className="hidden text-[13px] text-label-secondary sm:inline">
                  {health.chunks_indexed} chunks
                </span>
              )}
            </div>
          </div>
        </div>
      </motion.header>

      <div
        ref={scrollRef}
        className="flex min-h-0 flex-1 flex-col overflow-y-auto overscroll-contain"
      >
        <div className="mx-auto flex w-full max-w-chat flex-1 flex-col">
          <MessageList
            messages={messages}
            onSourceSelect={setSelectedSource}
            onExampleSelect={submit}
          />
        </div>
      </div>

      <Composer
        value={input}
        onChange={setInput}
        onSend={handleSend}
        onStop={stop}
        isStreaming={isStreaming}
        disabled={!online}
        onUpload={handleUpload}
        uploading={uploading}
      />

      <input
        ref={fileInputRef}
        type="file"
        accept=".txt,.md,.pdf"
        multiple
        className="hidden"
        onChange={(e) => {
          if (e.target.files?.length) {
            handleUpload(e.target.files);
            e.target.value = "";
          }
        }}
      />

      <UploadsSheet
        open={uploadsOpen}
        files={files}
        onClose={() => setUploadsOpen(false)}
        onDelete={handleDeleteFile}
        onUploadClick={() => fileInputRef.current?.click()}
      />

      <BottomSheet
        source={selectedSource}
        onClose={() => setSelectedSource(null)}
      />
    </div>
  );
}
