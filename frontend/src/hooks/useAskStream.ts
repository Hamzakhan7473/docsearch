import { useCallback, useRef, useState } from "react";
import type { Source } from "../types";

export type AskStreamHandlers = {
  onSources: (sources: Source[]) => void;
  onToken: (token: string) => void;
  onDone: () => void;
  onError: (message: string) => void;
};

function parseSseBlock(block: string): { event: string; data: string } | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
  }
  if (dataLines.length === 0) return null;
  return { event, data: dataLines.join("\n") };
}

async function consumeAskStream(
  body: { question: string; k?: number },
  handlers: AskStreamHandlers,
  signal: AbortSignal
) {
  const res = await fetch("/api/ask", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify(body),
    signal,
  });

  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(text || `Request failed (${res.status})`);
  }
  if (!res.body) throw new Error("No response body");

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const raw = buffer.slice(0, boundary).trim();
      buffer = buffer.slice(boundary + 2);
      if (raw) {
        const parsed = parseSseBlock(raw);
        if (parsed) dispatchEvent(parsed.event, parsed.data, handlers);
      }
      boundary = buffer.indexOf("\n\n");
    }
  }

  const tail = buffer.trim();
  if (tail) {
    const parsed = parseSseBlock(tail);
    if (parsed) dispatchEvent(parsed.event, parsed.data, handlers);
  }
}

function dispatchEvent(
  event: string,
  data: string,
  handlers: AskStreamHandlers
) {
  if (event === "sources") {
    const payload = JSON.parse(data) as { sources: Source[] };
    handlers.onSources(payload.sources ?? []);
    return;
  }
  if (event === "token") {
    const payload = JSON.parse(data) as { token: string };
    if (payload.token) handlers.onToken(payload.token);
    return;
  }
  if (event === "done") {
    handlers.onDone();
    return;
  }
  if (event === "error") {
    const payload = JSON.parse(data) as { message?: string };
    handlers.onError(payload.message ?? "Unknown error");
  }
}

export function useAskStream() {
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const stop = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsStreaming(false);
  }, []);

  const ask = useCallback(
    async (question: string, handlers: AskStreamHandlers, k = 5) => {
      stop();
      const controller = new AbortController();
      abortRef.current = controller;
      setIsStreaming(true);

      try {
        await consumeAskStream({ question, k }, handlers, controller.signal);
      } catch (err) {
        if (controller.signal.aborted) return;
        const message =
          err instanceof Error ? err.message : "Something went wrong";
        handlers.onError(message);
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null;
          setIsStreaming(false);
        }
      }
    },
    [stop]
  );

  return { ask, stop, isStreaming };
}
