"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { API_BASE } from "@/lib/api";

export type StreamState = "connecting" | "live" | "polling";

/**
 * Subscribes to a paper session's Server-Sent Events stream and refreshes the session's queries when
 * the worker reports progress. EventSource reconnects automatically (the server sends `retry: 5000`
 * and closes long-lived streams periodically); queries keep polling as a fallback either way.
 */
export function useSessionStream(sessionId: string, enabled: boolean): StreamState {
  const qc = useQueryClient();
  const [state, setState] = useState<StreamState>("connecting");

  const supported = typeof EventSource !== "undefined";
  useEffect(() => {
    if (!enabled || !supported) return;
    const source = new EventSource(`${API_BASE}/paper-sessions/${sessionId}/stream`, { withCredentials: true });
    const refresh = () => {
      void qc.invalidateQueries({ queryKey: ["paper-session", sessionId] });
    };
    source.addEventListener("hello", () => setState("live"));
    source.addEventListener("update", () => {
      setState("live");
      refresh();
    });
    source.addEventListener("unavailable", () => setState("polling"));
    source.onerror = () => setState(source.readyState === EventSource.CLOSED ? "polling" : "connecting");
    return () => source.close();
  }, [sessionId, enabled, supported, qc]);

  return enabled && supported ? state : "polling";
}
