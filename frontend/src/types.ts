export type Source = {
  path: string;
  snippet: string;
};

export type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  streaming?: boolean;
};

export type HealthResponse = {
  status: string;
  chunks_indexed: number;
  model: string;
  folder: string;
  uploads_pending?: number;
};

export type FileJob = {
  job_id: string;
  filename: string;
  status: "queued" | "processing" | "indexed" | "error" | string;
  chunks: number;
  error?: string | null;
};

export const EXAMPLE_QUESTIONS = [
  "What is vector quantization?",
  "How does TurboQuant compress embeddings?",
  "Explain semantic search in plain language",
] as const;

export const ACCEPTED_UPLOAD_TYPES = ".txt,.md,.pdf";
