# TypeScript SSE Client Using fetch + ReadableStream (No EventSource)

**Language**: typescript
**Technology**: sse
**Feature**: sse-streaming
**Source project**: db-chat-nl-master
**Key files**: frontend/src/services/api.ts, frontend/src/types/chat.ts

---

## Overview

A typed SSE client that uses `fetch` + `ReadableStream` + `TextDecoder` instead of the
browser's `EventSource` API. The standard `EventSource` API does not support POST
requests or custom headers (including `Authorization: Bearer`), making it unusable for
authenticated streaming endpoints.

This implementation: sends POST with a JSON body and Bearer token, reads the response
body as a `ReadableStream`, decodes UTF-8 chunks incrementally with a line buffer to
handle messages split across chunks, parses `data: {...}` lines as JSON, and dispatches
each parsed event to a typed callback. An `AbortSignal` enables mid-stream cancellation.

The event contract is defined as a TypeScript discriminated union with 10 variants,
enabling exhaustive `switch` handling with full type inference per event type.

## Code

```typescript
// frontend/src/services/api.ts (streaming section)

// ---------- Discriminated union for all SSE event types ----------

export interface StreamThinkingStartEvent { type: 'thinking_start'; }
export interface StreamThinkingEvent      { type: 'thinking'; content: string; }
export interface StreamThinkingEndEvent   { type: 'thinking_end'; }
export interface StreamTextEvent          { type: 'text'; content: string; }

export interface StreamToolStartEvent {
  type: 'tool_start';
  tool: string;
  query: string;
  reasoning?: string;
}

export interface StreamToolResultEvent {
  type: 'tool_result';
  query: string;
  success: boolean;
  rows?: number;
  time_ms?: number;
  columns?: string[];
  data?: unknown[][];
  error?: string;
}

export interface StreamErrorEvent  { type: 'error'; message: string; }

export interface StreamDoneEvent {
  type: 'done';
  queries: Array<{
    query: string; success: boolean;
    rows?: number; time_ms?: number; error?: string;
  }>;
  conversation_id?: string;
}

export interface StreamHeartbeatEvent { type: 'heartbeat'; }

export interface StreamClarificationEvent {
  type: 'clarification_needed';
  question: string;
  options: string[];
  context?: string;
}

export interface StreamWaitingForClarificationEvent {
  type: 'waiting_for_clarification';
  question: string;
  options: string[];
}

export type StreamEvent =
  | StreamThinkingStartEvent
  | StreamThinkingEvent
  | StreamThinkingEndEvent
  | StreamTextEvent
  | StreamToolStartEvent
  | StreamToolResultEvent
  | StreamErrorEvent
  | StreamDoneEvent
  | StreamHeartbeatEvent
  | StreamClarificationEvent
  | StreamWaitingForClarificationEvent;


// ---------- SSE client ----------

const API_BASE = '/api/v1';

/**
 * Retrieve the auth token stored by the AuthProvider.
 */
export function getAuthToken(): string | null {
  return localStorage.getItem('auth_token');
}

export function getAuthHeaders(): Record<string, string> {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/**
 * Send a message and stream the response via SSE.
 *
 * Uses fetch ReadableStream instead of EventSource because:
 * - EventSource does not support POST bodies
 * - EventSource does not support custom Authorization headers
 */
export async function sendMessageStreaming(
  message: string,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
  conversationId?: string | null
): Promise<void> {
  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({
      message,
      conversation_id: conversationId || undefined,
    }),
    signal,
  });

  if (!response.ok) {
    throw new ApiError(response.status, 'Stream request failed');
  }

  const reader = response.body?.getReader();
  if (!reader) throw new ApiError(500, 'No response body');

  const decoder = new TextDecoder();
  let buffer = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      // Decode chunk incrementally — { stream: true } handles multi-byte sequences
      buffer += decoder.decode(value, { stream: true });

      // Split on newlines; keep any incomplete trailing line in the buffer
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          if (data.trim()) {
            try {
              const event = JSON.parse(data) as StreamEvent;
              onEvent(event);
            } catch {
              console.error('Failed to parse SSE event:', data);
            }
          }
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}
```

## How It Works

1. **Why not `EventSource`**: The browser's built-in `EventSource` only supports GET
   requests with no body and no custom headers. This project's `/chat/stream` endpoint
   is a POST that requires a JSON body (the message text) and an `Authorization: Bearer`
   header. `fetch` with `ReadableStream` has none of these restrictions.

2. **Incremental chunk decoding**: `TextDecoder` with `{ stream: true }` handles UTF-8
   sequences that span chunk boundaries (e.g., a 3-byte emoji split across two network
   packets). Without `stream: true`, the decoder would insert replacement characters.

3. **Line buffer**: `buffer.split('\n')` splits each chunk into lines, but the last
   element may be incomplete if the chunk ended mid-line. `lines.pop()` removes and
   keeps that partial line in `buffer` to be prepended to the next chunk's data.

4. **SSE framing**: The server sends `data: {...json...}\n\n`. The client checks for
   `line.startsWith('data: ')` and slices off the 6-character prefix before parsing.
   Non-data lines (blank lines, comment lines starting with `:`) are skipped silently.

5. **AbortSignal integration**: The `signal` parameter is passed directly to `fetch`.
   When `AbortController.abort()` is called (e.g., user clicks Cancel), `fetch` throws
   an `AbortError` that propagates to the caller. The `finally` block releases the
   reader lock so the response body stream is properly cleaned up.

6. **Discriminated union dispatch**: Because `StreamEvent` is a discriminated union on
   `type`, a `switch (event.type)` in the consumer automatically narrows the type in
   each case branch. For example, in `case 'tool_result':`, TypeScript knows
   `event.rows` and `event.columns` exist without explicit casting.

## Usage

```typescript
// In useChat.ts:

await sendMessageStreaming(
  message,
  (event: StreamEvent) => {
    switch (event.type) {
      case 'text':
        // event.content is string — TypeScript knows this
        fullText += event.content;
        break;
      case 'tool_result':
        // event.columns is string[] | undefined — TypeScript knows this
        if (event.success) console.log(`Got ${event.rows} rows`);
        break;
      case 'done':
        setConversationId(event.conversation_id ?? null);
        break;
      case 'heartbeat':
        break; // keep-alive, no action needed
    }
  },
  abortController.signal,
  conversationId
);
```

## Related

- Technology: [[sse]]
- Technology: [[typescript]]
- Feature: [[sse-streaming]]
- Project: [[db-chat-nl-master]]
