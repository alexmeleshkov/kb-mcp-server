# Server-Sent Events (SSE)

**Category**: Web Protocol / Real-time Communication
**Website**: https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events
**Documentation**: https://html.spec.whatwg.org/multipage/server-sent-events.html

---

## Overview

SSE is the real-time streaming protocol used to deliver Claude's processing stages to the browser as they happen — thinking, SQL generation, query execution, and final response. The project uses a custom SSE implementation (not the browser's `EventSource` API) to support POST requests with auth headers.

---

## db-chat-nl-master Implementation

**Role**: Real-time delivery of LLM processing stages from backend to frontend.

**Files**:
- `backend/app/api/routes.py` — `POST /api/v1/chat/stream`: wraps `generate_events()` in `StreamingResponse`
- `backend/app/services/llm.py` — `process_with_tools_streaming()`: yields event dicts that are JSON-serialized to SSE format
- `frontend/src/services/api.ts` — `sendMessageStreaming()`: fetch + `ReadableStream` + `TextDecoder` SSE parser
- `frontend/src/hooks/useChat.ts` — state machine consuming `StreamEvent` discriminated union
- `frontend/src/components/ChatContainer.tsx` — displays streaming state visually

**SSE Event Types** (discriminated union in `api.ts`):
```
thinking_start | thinking | thinking_end  — extended thinking display
text                                       — incremental response text
tool_start                                 — SQL query about to execute (includes query text)
tool_result                                — SQL result (success, rows, columns, data[][])
clarification_needed                       — AI asking for disambiguation
waiting_for_clarification                  — stops stream, keeps clarification visible
heartbeat                                  — keep-alive (every 15s)
done                                       — final event (queries[], conversation_id)
error                                      — exception message
```

**Backend SSE Format** (in `generate_events()` in `routes.py`):
```python
yield f"data: {json.dumps(event)}\n\n"
```
Response headers: `Cache-Control: no-cache`, `Connection: keep-alive`, `X-Accel-Buffering: no` (disables nginx proxy buffering).

**Frontend SSE Parser** (in `sendMessageStreaming()` in `api.ts`):
- Uses `fetch()` + `response.body.getReader()` + `TextDecoder` — bypasses `EventSource` to support POST method and `Authorization` header
- Buffer: incomplete lines held in `buffer` string until `\n\n` delimiter
- Line parsing: `line.startsWith('data: ')` → slice 6 chars → `JSON.parse`

**Heartbeat Mechanism** (`llm.py`):
- `HEARTBEAT_INTERVAL = 15` seconds
- A background thread (`threading.Thread`) sends `{"type": "heartbeat"}` every 15s into a queue
- Prevents Heroku's 55-second response timeout from killing long LLM calls

**ThreadPoolExecutor for SQL Execution**:
- `_sql_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="sql_exec")`
- SQL runs in executor thread; main streaming thread yields heartbeats while waiting
- Azure SQL timeout: 60s (`QUERY_TIMEOUT_SEC=60`)

**Frontend State Machine** (`useChat.ts` `streamingState`):
- `progressStage`: `connecting` → `thinking` → `generating_sql` → `executing_query` → `processing_results`
- Elapsed time counter: `setInterval` every 100ms while `isStreaming=true`
- Cancellation: `AbortController` signal passed to `fetch()`; `AbortError` caught and cleans state

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[sse-streaming]], [[natural-language-sql]]
**Technologies often used with**: [[fastapi]], [[anthropic-claude]], [[react-hooks]], [[typescript]]
