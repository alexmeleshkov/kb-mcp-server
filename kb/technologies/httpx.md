# httpx

**Category**: Library / HTTP Client
**Website**: https://www.python-httpx.org
**Documentation**: https://www.python-httpx.org/docs

---

## Overview

httpx is used exclusively in the project's test/smoke scripts for making HTTP requests against the production API, including consuming SSE streams.

---

## db-chat-nl-master Implementation

**Role**: HTTP client for smoke tests and regression testing of the live API.

**File**: `backend/scripts/test_chat.py`

**Target**: Production API at `https://www.itfcanalysis.com/api/v1` — runs against deployed Heroku instance, not localhost.

**SSE stream consumption**: Uses `httpx.Client.stream()` context manager with `response.iter_text()` to read chunked SSE responses:

```python
with httpx.Client(timeout=120) as client:
    with client.stream("POST", f"{API_URL}/chat/stream",
                       json={"message": question}) as response:
        buffer = ""
        for chunk in response.iter_text():
            buffer += chunk
            lines = buffer.split("\n")
            buffer = lines.pop()
            for line in lines:
                if line.startswith("data: "):
                    yield json.loads(line[6:].strip())
```

The buffer-and-split pattern handles SSE frames split across HTTP chunks.

**Test coverage**: 16 test cases covering counts, GROUP BY, filters, aggregations, joins, schema exploration, and edge cases (empty results, complex aggregations). Each test validates: response text length > 0, no error events.

**Event types observed**: `text`, `tool_result`, `error`, `done`, `heartbeat` — heartbeat events printed as `[heartbeat]` in console output.

**Health check**: `httpx.get(f"{API_URL}/health", timeout=10)` called first — exits `sys.exit(1)` if health check fails.

**Results persistence**: saves `test_results.json` with per-test `success`, `response_text[:500]`, `queries_executed`, `errors`, `time_seconds`.

**Not used in** main application code — httpx is test-only. The frontend uses `fetch()` for SSE streaming, not httpx.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Technologies often used with**: [[fastapi]], [[sse]]
