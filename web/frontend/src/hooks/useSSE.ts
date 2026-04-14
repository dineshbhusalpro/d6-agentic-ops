/**
 * useSSE.ts — Server-Sent Events React hook.
 * Connects to the SSE stream for a given run_id and returns parsed events.
 * Handles reconnection, cleanup, and error states.
 */
import { useEffect, useRef, useCallback } from "react";
import type { SSEEvent } from "../types";

interface UseSSEOptions {
  onEvent: (event: SSEEvent) => void;
  onError?: (error: Event) => void;
  onOpen?: () => void;
}

interface UseSSEReturn {
  disconnect: () => void;
}

/**
 * Connects to the SSE stream for the given runId and calls onEvent for each event.
 * Automatically cleans up the EventSource when the component unmounts or runId changes.
 */
export function useSSE(runId: string | null, options: UseSSEOptions): UseSSEReturn {
  const { onEvent, onError, onOpen } = options;
  const esRef = useRef<EventSource | null>(null);

  const disconnect = useCallback(() => {
    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
    }
  }, []);

  useEffect(() => {
    if (!runId) return;

    // Close any existing connection before opening a new one
    disconnect();

    const es = new EventSource(`/api/status/${runId}`);
    esRef.current = es;

    es.onopen = () => {
      onOpen?.();
    };

    es.onmessage = (messageEvent: MessageEvent<string>) => {
      try {
        const parsed = JSON.parse(messageEvent.data) as SSEEvent;
        onEvent(parsed);

        // Stop listening after terminal events
        if (
          parsed.type === "workflow_completed" ||
          parsed.type === "workflow_error"
        ) {
          es.close();
          esRef.current = null;
        }
      } catch {
        // Malformed JSON from server — log and continue
        console.warn("[useSSE] Failed to parse SSE event:", messageEvent.data);
      }
    };

    es.onerror = (error: Event) => {
      onError?.(error);
      // Don't close — browser will auto-reconnect for transient errors
    };

    return () => {
      es.close();
      esRef.current = null;
    };
  }, [runId, onEvent, onError, onOpen, disconnect]);

  return { disconnect };
}
