# SSE Streaming

**uses**: [[fastapi]], [[sse]], [[anthropic-claude]], [[heroku]], [[react-hooks]], [[typescript]]

---

## Overview

Server-Sent Events streaming pipeline that delivers real-time LLM processing stages from the FastAPI backend to the React frontend. Covers 9 distinct event types emitted during Claude's agentic tool-use loop, with a 15-second heartbeat to prevent Heroku's 55-second response timeout.

**Key characteristics**:
- 9 SSE event types: `thinking_start`, `thinking`, `thinking_end`, `text`, `tool_start`, `tool_result`, `done`, `error`, `heartbeat`, `clarification_needed`, `waiting_for_clarification`
- Heartbeat thread runs in parallel with the main Claude stream (every 15 seconds)
- Frontend uses `fetch` + `ReadableStream` instead of `EventSource` (allows POST + custom headers)
- `AbortController` enables stream cancellation from the frontend

---

## File Structure

```
backend/app/
  api/
    routes.py              # POST /chat/stream — StreamingResponse
  services/
    llm.py                 # Heartbeat thread + event generator
frontend/src/
  services/
    api.ts                 # sendMessageStreaming() — fetch + ReadableStream parser
  hooks/
    useChat.ts             # useChat() — SSE state machine with 9 event handlers
  components/
    ChatContainer.tsx      # Visual rendering of streaming states
```

---

## Implementation Patterns

### 1. Backend — Heartbeat Thread (llm.py)

**Purpose**: Prevents Heroku's 55-second response timeout during long-running Claude inference.

**Implementation**:
```python
HEARTBEAT_INTERVAL = 15  # seconds

def _run_with_heartbeat(stream_func, response_queue):
    # Heartbeat thread fires every 15s
    # Main thread runs Claude stream
    # Both push to shared queue
    # Consumer yields queue items as SSE
```

The heartbeat emits: `{"type": "heartbeat"}` — frontend ignores these.

### 2. Backend — Event Generation (routes.py)

**`generate_events()` generator** (called inside `StreamingResponse`):

Event shapes:
```python
{"type": "thinking_start"}
{"type": "thinking", "content": "<thinking text chunk>"}
{"type": "thinking_end"}
{"type": "text", "content": "<response text chunk>"}
{"type": "tool_start", "tool": "execute_sql", "query": "<sql>"}
{"type": "tool_result", "success": bool, "rows": int, "columns": [...], "data": [[...]], "error": str}
{"type": "clarification_needed", "question": str, "options": [...], "context": str}
{"type": "waiting_for_clarification"}
{"type": "done", "queries": [...], "conversation_id": "<uuid>"}
{"type": "error", "message": "<error>"}
{"type": "heartbeat"}
```

Response headers set on `StreamingResponse`:
```python
headers={
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no"   # Disable nginx buffering
}
```

### 3. Frontend — SSE Client (api.ts)

**Why `fetch` instead of `EventSource`**: `EventSource` only supports GET requests without custom headers. This project needs POST (to send message body) and `Authorization: Bearer` header.

**`sendMessageStreaming()` flow**:
1. `fetch('/api/chat/stream', {method: 'POST', signal, ...})` with AbortController signal
2. Read `response.body.getReader()` as `ReadableStream`
3. `TextDecoder` reads chunks; split on `\n\n` to get SSE messages
4. Parse `data: {...}` lines as JSON
5. Call `onEvent(parsed)` callback for each event

**TypeScript event union type** (types/chat.ts):
```typescript
type StreamEvent =
  | { type: 'thinking_start' }
  | { type: 'thinking'; content: string }
  | { type: 'thinking_end' }
  | { type: 'text'; content: string }
  | { type: 'tool_start'; tool: string; query: string }
  | { type: 'tool_result'; success: boolean; rows?: number; columns?: string[]; data?: unknown[][]; error?: string }
  | { type: 'done'; queries: unknown[]; conversation_id: string }
  | { type: 'error'; message: string }
  | { type: 'heartbeat' }
  | { type: 'clarification_needed'; question: string; options: string[]; context?: string }
  | { type: 'waiting_for_clarification' }
```

### 4. Frontend — State Machine (useChat.ts)

**`StreamingState` interface**:
```typescript
interface StreamingState {
  isStreaming: boolean;
  currentText: string;
  currentQuery: string | null;
  queryStatus: 'idle' | 'executing' | 'success' | 'error';
  isThinking: boolean;
  thinkingText: string;
  elapsedMs: number;
  progressStage: 'connecting' | 'thinking' | 'generating_sql' | 'executing_query' | 'processing_results';
  clarification: ClarificationRequest | null;
}
```

**Stage transitions**:
- `thinking_start` → `isThinking=true`, `progressStage='thinking'`
- `thinking_end` → `isThinking=false`, `progressStage='generating_sql'`
- `tool_start` → `queryStatus='executing'`, `progressStage='executing_query'`
- `tool_result` success → `queryStatus='success'`, `progressStage='processing_results'`
- `tool_result` error → `queryStatus='error'`, `progressStage='generating_sql'` (Claude retries)
- `text` → appends to `currentText`, `progressStage='processing_results'`
- `done` → resets all streaming state, appends final `ChatMessage` to messages array

**Elapsed time timer**: `setInterval` at 100ms cadence, updates `elapsedMs`. Clears on stream end.

**Cancellation**: `AbortController.abort()` in `cancelStream()` — triggers `AbortError` caught by the try/catch, resets streaming state without adding an error message.

---

## Dependencies

**Backend**:
- `fastapi.responses.StreamingResponse` — ASGI streaming
- `concurrent.futures.ThreadPoolExecutor` — SQL execution isolation
- `anthropic` — streaming SDK

**Frontend NPM packages**:
- No special package — uses native `fetch` + `ReadableStream` + `TextDecoder`

---

## Integration Points

**Data flow**: `ChatContainer` → `useChat.sendUserMessage()` → `api.sendMessageStreaming()` → `POST /chat/stream` → `llm_service.process_with_tools_streaming()` → SSE events → `useChat` state updates → `ChatContainer` re-renders

**ChatContainer visual states**:
- `isThinking`: shows pulsing clock icon + "Thinking deeply..." + last 100 chars of thinking text
- `queryStatus === 'executing'`: spinning icon + "Executing SQL query..." + elapsed time
- `queryStatus === 'success'`: checkmark + "Query executed successfully"
- `queryStatus === 'error'`: X mark + "Query failed, retrying..."
- After 15s: shows "Try simpler question" cancel button
- After 20s: progress message overrides to "This query is complex, still working... (Ns)"

---

## Error Handling

- Backend stream error: caught in `generate_events()`, emits `{"type": "error", ...}` then `{"type": "done", ...}` to close the stream cleanly
- Frontend abort: `AbortError` treated as user-initiated cancel, no error shown
- Frontend timeout errors: mapped to user-friendly message about "complex query, try being more specific"
- Partial content on error: if `fullText` has content when error occurs, adds partial message with error appended

---

## ### db-chat-nl-master Implementation

- Heartbeat interval: 15 seconds (`HEARTBEAT_INTERVAL = 15` in llm.py)
- Deployed on Heroku Standard-2X; Heroku timeout is 55 seconds, heartbeat fires at 15s intervals
- `X-Accel-Buffering: no` header specifically disables nginx buffering on Heroku
- Frontend AbortController timeout: none — user manually cancels or retry after 15s prompt
- Clarification flow: when Claude emits `clarification_needed`, frontend renders option buttons; user selects → `sendUserMessage(option)` called again
