import { useCallback, useEffect, useState } from "react";
import type { HealthResponse } from "../types";

export function useHealth(pollMs = 15_000) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [online, setOnline] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error("health failed");
      const data = (await res.json()) as HealthResponse;
      setHealth(data);
      setOnline(data.status === "ok");
    } catch {
      setHealth(null);
      setOnline(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    const id = window.setInterval(refresh, pollMs);
    return () => window.clearInterval(id);
  }, [refresh, pollMs]);

  return { health, online, refresh };
}
