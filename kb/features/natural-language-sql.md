# Natural Language to SQL

**uses**: [[anthropic-claude]], [[fastapi]], [[sse]], [[postgresql]], [[duckdb]]

---

## Overview

Core feature that translates natural language questions into SQL queries and executes them against the configured database. Uses Claude Opus 4 (`claude-opus-4-20250514`) with Tool Use for agentic SQL generation and extended thinking (5000 token budget) for complex queries.

**Key characteristics**:
- Agentic loop: Claude calls `execute_sql` tool, sees results, and can retry or refine
- Extended thinking enabled (5000 token budget) for multi-step reasoning
- Few-shot examples injected per-database (static Ipswich examples + learned from RDS)
- Conversation history (last 10 messages) provided as context for multi-turn sessions
- Sample data (3 rows per table) included in every prompt to improve column/value accuracy

---

## File Structure

```
backend/app/
  services/
    llm.py                     # LLMService — main streaming loop, tool handling
    chat.py                    # ChatService — orchestrator (non-streaming path)
    query_intelligence.py      # FewShotStore, QueryCache, QueryValidator
    ipswich_examples.py        # Static domain-specific few-shot examples
  api/
    routes.py                  # POST /chat/stream endpoint
  schemas/
    chat.py                    # ChatRequest, ChatResponse, QueryResult types
```

---

## Implementation Patterns

### 1. Streaming Tool-Use Loop (llm.py)

**Purpose**: Drives the agentic Claude interaction over SSE, emitting typed events for each stage.

**Tool definition**:
```python
execute_sql_tool = {
    "name": "execute_sql",
    "description": "Execute a SQL query against the database.",
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The SQL query to execute"}
        },
        "required": ["query"]
    }
}
```

**Complete flow** (`process_with_tools_streaming`):
1. Build system prompt with schema string, sample data, few-shot examples, glossary, error patterns, and schema analysis hints
2. Call `anthropic.messages.stream()` with `thinking={"type": "enabled", "budget_tokens": 5000}`
3. For each `RawMessageStreamEvent`:
   - `thinking_delta` → emit `{"type": "thinking", "content": delta}`
   - `text_delta` → emit `{"type": "text", "content": delta}`
   - `tool_use` block → emit `tool_start`, run SQL in `ThreadPoolExecutor` with 45s timeout, emit `tool_result`
4. If model requests another tool call (retry logic), loop continues
5. Emit `{"type": "done", "queries": [...], "conversation_id": "..."}` on completion
6. Heartbeat thread fires every 15 seconds emitting `{"type": "heartbeat"}` — prevents Heroku's 55s response timeout

**SQL execution wrapper** (in `ThreadPoolExecutor`):
- Submit `execute_sql_func(query)` to `_sql_executor` (max_workers=2)
- `future.result(timeout=45)` — raises `FuturesTimeoutError` if query exceeds 45s
- On timeout, emits `tool_result` with error; Claude can then try a simpler query

**All behaviors**:
- `HEARTBEAT_INTERVAL = 15` seconds (constant in llm.py)
- `_sql_executor = ThreadPoolExecutor(max_workers=2)` — module-level singleton
- `serialize_value()` converts `datetime/date → isoformat`, `Decimal → float`, `bytes → utf-8 string`
- `serialize_rows()` applies `serialize_value` to all cells before JSON encoding
- Schema passed as `DatabaseSchema.to_compact_string()` — not raw JSON

**Integration points**:
- Called by `routes.py:stream_chat()` via `llm_service.process_with_tools_streaming(...)`
- Calls `execute_sql_func` (injected, usually `db_service.execute_query`)
- Reads from `get_query_cache()`, `get_few_shot_store()`, `get_query_validator()` singletons

**Error handling**:
- SQL timeout (45s): emits `tool_result` with error, Claude retries
- JSON serialization errors: `serialize_value` falls back to string representation
- Stream errors: caught in `routes.py`'s `generate_events()`, emits `error` + `done` events

### 2. Route Handler (routes.py — `POST /chat/stream`)

**Complete flow**:
1. Optional JWT auth: extracts Bearer token from `Authorization` header, calls `auth_service.verify_token()`
2. If authenticated: checks/creates PostgreSQL conversation record in RDS via `app_data`
3. Saves user message to RDS (`app_data.add_message(pg_conversation_id, "user", ...)`)
4. Gets in-memory conversation from `conversation_store.get_or_create()`
5. Gets last 10 messages as LLM history via `conversation.get_history_for_llm(max_messages=10)`
6. Adds user message to in-memory store
7. Calls `llm_service.process_with_tools_streaming(...)` — iterates SSE events
8. On `done` event: saves assistant response to RDS, updates in-memory store
9. Returns `StreamingResponse(generate_events(), media_type="text/event-stream")` with headers `Cache-Control: no-cache`, `Connection: keep-alive`, `X-Accel-Buffering: no`

### 3. Few-Shot Context (query_intelligence.py)

**FewShotStore** — database-specific few-shot example management:
- `IPSWICH_DATABASE_IDS = {'azure_ipswich', 'ipswich', 'itfc'}` — static examples only for these
- Priority order: learned (RDS) > static (ipswich_examples.py) > dynamic (session)
- Weighted word overlap scoring — domain terms like `'hospitality': 4`, `'ballot': 4`, `'ticket': 3`
- `get_similar_examples(question, max_examples=3)` deduplicates by question text

**QueryCache** — LRU cache (max 100 entries):
- Key: `md5(normalized_question + ":" + schema_hash)`
- Cache hit logged at INFO level

**QueryValidator** — schema-based pre-validation:
- Extracts table/column references from SQL with regex
- Warns (but doesn't block) if ≤3 potentially missing columns (lets DB give precise error)
- Blocks if referenced tables don't exist in schema

---

## Dependencies

**Backend Python packages**:
- `anthropic` — Anthropic Python SDK for Claude API calls
- `concurrent.futures.ThreadPoolExecutor` — stdlib, SQL execution with timeout

**Configuration (environment variables)**:
- `ANTHROPIC_API_KEY` — Claude API key
- `DB_MODE` — selects database backend (`duckdb`, `azure`, `postgres`)

---

## Integration Points

**Routes** (`routes.py`):
```python
for event in llm_service.process_with_tools_streaming(
    user_question=chat_request.message,
    schema=schema,
    execute_sql_func=db_service.execute_query,
    conversation_history=history,
    sample_data=sample_data,
    database_id=db_id,
    database_type=db_type
):
    yield f"data: {json.dumps(event)}\n\n"
```

**Learning integration**: After successful queries, `FewShotStore.add_example()` is called, which persists to `LearningStore` → RDS `learned_queries` table.

---

## Usage Examples

### Streaming request
```http
POST /chat/stream
Content-Type: application/json
Authorization: Bearer <token>

{"message": "How many fans bought tickets in 2024?", "conversation_id": null}
```

**SSE event sequence**:
```
data: {"type": "thinking_start"}
data: {"type": "thinking", "content": "..."}
data: {"type": "thinking_end"}
data: {"type": "tool_start", "tool": "execute_sql", "query": "SELECT COUNT(*) ..."}
data: {"type": "tool_result", "success": true, "rows": 1, "columns": ["count"], "data": [[4521]]}
data: {"type": "text", "content": "There were 4,521 fans..."}
data: {"type": "done", "queries": [...], "conversation_id": "uuid"}
```

---

## Security Considerations

- All SQL passes through `BaseDatabaseService.validate_query()` before execution — SELECT/WITH only, blocks INSERT/UPDATE/DELETE/DROP/TRUNCATE/ALTER/CREATE/EXEC/GRANT/REVOKE
- Token auth is optional on `/chat/stream` — unauthenticated requests are allowed but not persisted to RDS
- SQL execution runs in isolated `ThreadPoolExecutor` thread with 45s hard timeout

---

## ### db-chat-nl-master Implementation

- Model: `claude-opus-4-20250514` (Claude Opus 4), not configurable at runtime
- Extended thinking budget: 5000 tokens (hardcoded in llm.py)
- Heartbeat interval: 15 seconds (constant `HEARTBEAT_INTERVAL`)
- SQL execution timeout: 45 seconds (`future.result(timeout=45)`)
- Conversation history window: last 10 messages
- Sample data per table for prompt context: 3 rows
- Static few-shot examples active only for database IDs: `azure_ipswich`, `ipswich`, `itfc`
- Domain glossary loaded from `ipswich_examples.py` for Ipswich databases
