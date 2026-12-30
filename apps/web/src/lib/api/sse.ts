import { publicEnv } from "@/lib/env";
import {
  getBrowserAccessToken,
  refreshBrowserAccessToken,
} from "@/lib/api/client";

export interface AnalysisStreamEvent {
  seq: number;
  type: "run.status" | "report.ready" | "run.failed";
  payload: Record<string, unknown>;
}

const ALLOWED_EVENT_TYPES = new Set(["run.status", "report.ready", "run.failed"]);
const TERMINAL_STATUSES = new Set(["completed", "failed", "cancelled"]);

export function isTerminalAnalysisStatus(status: string): boolean {
  return TERMINAL_STATUSES.has(status);
}

export function parseSseBlock(block: string): AnalysisStreamEvent | null {
  const lines = block.split(/\r?\n/);
  let rawId: string | null = null;
  let rawEvent: string | null = null;
  const dataLines: string[] = [];

  for (const line of lines) {
    if (!line || line.startsWith(":")) continue;
    const colonIndex = line.indexOf(":");
    const field = colonIndex === -1 ? line : line.slice(0, colonIndex);
    let value = colonIndex === -1 ? "" : line.slice(colonIndex + 1);
    if (value.startsWith(" ")) value = value.slice(1);

    if (field === "id") rawId = value;
    else if (field === "event") rawEvent = value;
    else if (field === "data") dataLines.push(value);
  }

  if (!rawId || !rawEvent || !ALLOWED_EVENT_TYPES.has(rawEvent) || dataLines.length === 0) {
    return null;
  }

  const seq = Number.parseInt(rawId, 10);
  if (!Number.isInteger(seq) || seq < 0) return null;

  try {
    const parsed = JSON.parse(dataLines.join("\n"));
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return null;
    return {
      seq,
      type: rawEvent as AnalysisStreamEvent["type"],
      payload: parsed as Record<string, unknown>,
    };
  } catch {
    return null;
  }
}

export interface StreamAnalysisEventsOptions {
  analysisId: string;
  initialLastEventId?: number;
  signal: AbortSignal;
  onEvent: (event: AnalysisStreamEvent) => void;
  onConnectionState?: (state: "connecting" | "connected" | "reconnecting" | "closed") => void;
  onAuthError?: () => void;
  onStreamError?: (message: string) => void;
  maxReconnectAttempts?: number;
}

export async function streamAnalysisEvents(
  options: StreamAnalysisEventsOptions
): Promise<void> {
  const maxAttempts = options.maxReconnectAttempts ?? 5;
  let lastEventId = options.initialLastEventId ?? 0;
  let reconnectAttempt = 0;
  let refreshedOn401 = false;

  while (!options.signal.aborted) {
    options.onConnectionState?.(reconnectAttempt === 0 ? "connecting" : "reconnecting");

    const token = await getBrowserAccessToken();
    const headers = new Headers({
      Accept: "text/event-stream",
    });
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    if (lastEventId > 0) {
      headers.set("Last-Event-ID", String(lastEventId));
    }

    let response: Response;
    try {
      response = await fetch(
        `${publicEnv.apiUrl}/v1/analyses/${encodeURIComponent(options.analysisId)}/events`,
        {
          method: "GET",
          headers,
          cache: "no-store",
          signal: options.signal,
        }
      );
    } catch {
      if (options.signal.aborted) {
        options.onConnectionState?.("closed");
        return;
      }
      reconnectAttempt += 1;
      if (reconnectAttempt > maxAttempts) {
        options.onConnectionState?.("closed");
        options.onStreamError?.("Lost connection to live updates. Refresh to check status.");
        return;
      }
      await delayWithAbort(Math.min(1000 * 2 ** (reconnectAttempt - 1), 8000), options.signal);
      continue;
    }

    if (response.status === 401) {
      if (!refreshedOn401) {
        refreshedOn401 = true;
        const nextToken = await refreshBrowserAccessToken();
        if (nextToken) continue;
      }
      options.onConnectionState?.("closed");
      options.onAuthError?.();
      return;
    }

    if (response.status === 404) {
      options.onConnectionState?.("closed");
      options.onStreamError?.("This analysis could not be found.");
      return;
    }

    if (!response.ok || !response.body) {
      reconnectAttempt += 1;
      if (reconnectAttempt > maxAttempts) {
        options.onConnectionState?.("closed");
        options.onStreamError?.("Unable to maintain live progress updates.");
        return;
      }
      await delayWithAbort(Math.min(1000 * 2 ** (reconnectAttempt - 1), 8000), options.signal);
      continue;
    }

    reconnectAttempt = 0;
    refreshedOn401 = false;
    options.onConnectionState?.("connected");

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let reachedTerminal = false;

    try {
      const dispatchBlock = async (block: string): Promise<boolean> => {
        const parsed = parseSseBlock(block);
        if (!parsed || parsed.seq <= lastEventId) return false;
        lastEventId = parsed.seq;
        options.onEvent(parsed);

        if (
          parsed.type === "run.status" &&
          typeof parsed.payload.status === "string" &&
          isTerminalAnalysisStatus(parsed.payload.status)
        ) {
          reachedTerminal = true;
          await reader.cancel().catch(() => undefined);
          options.onConnectionState?.("closed");
          return true;
        }
        return false;
      };

      while (!options.signal.aborted) {
        const { value, done } = await reader.read();
        if (done) {
          buffer += decoder.decode();
          if (buffer.trim()) {
            const tailParts = buffer.split(/\r?\n\r?\n/);
            for (const part of tailParts) {
              if (await dispatchBlock(part)) return;
            }
          }
          break;
        }
        buffer += decoder.decode(value, { stream: true });

        const parts = buffer.split(/\r?\n\r?\n/);
        buffer = parts.pop() ?? "";

        for (const part of parts) {
          if (await dispatchBlock(part)) return;
        }
      }
    } catch {
      if (options.signal.aborted) {
        options.onConnectionState?.("closed");
        return;
      }
    } finally {
      reader.releaseLock();
    }

    if (reachedTerminal || options.signal.aborted) {
      options.onConnectionState?.("closed");
      return;
    }

    reconnectAttempt += 1;
    if (reconnectAttempt > maxAttempts) {
      options.onConnectionState?.("closed");
      options.onStreamError?.("Live update stream closed before completion.");
      return;
    }
    await delayWithAbort(Math.min(1000 * 2 ** (reconnectAttempt - 1), 8000), options.signal);
  }

  options.onConnectionState?.("closed");
}

function delayWithAbort(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    function onAbort() {
      clearTimeout(timer);
      resolve();
    }
    signal.addEventListener("abort", onAbort, { once: true });
  });
}
