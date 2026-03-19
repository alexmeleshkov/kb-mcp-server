# Anthropic Claude

**Category**: AI Service / LLM API
**Website**: https://www.anthropic.com
**Documentation**: https://docs.anthropic.com

---

## Overview

Claude is the primary AI engine in this project — every natural language question flows through Claude to produce SQL. The project uses Claude Opus 4 (`claude-opus-4-20250514`) with two distinct interaction modes: an agentic tool-use loop (primary path) and a legacy direct generation path. Extended thinking is enabled by default with a 5000-token budget.

---

## db-chat-nl-master Implementation

**Role**: NL-to-SQL engine with agentic tool execution, extended thinking, and SSE streaming.

**Configuration** (from `backend/app/core/config.py`):
- Model: `claude-opus-4-20250514` (env: `ANTHROPIC_MODEL`)
- Max tokens: `16000` (env: `ANTHROPIC_MAX_TOKENS`)
- Extended thinking: enabled by default (env: `ENABLE_EXTENDED_THINKING=true`)
- Thinking budget: `5000` tokens (env: `THINKING_BUDGET_TOKENS`)
- API key: env `ANTHROPIC_API_KEY`

**Files**:
- `backend/app/services/llm.py` — `LLMService` class: all Claude API calls, tool-use loop, streaming generator
- `backend/app/services/ipswich_examples.py` — domain-specific few-shot examples injected into prompts
- `backend/app/services/query_intelligence.py` — glossary + few-shot store retrieved per database_id
- `backend/app/services/chat.py` — calls `LLMService` to handle messages

**Two Tools Exposed to Claude** (defined as `SQL_TOOLS` in `llm.py`):
1. `execute_sql` — runs SELECT queries; returns columns + rows to Claude
2. `ask_clarification` — triggers a UI prompt for the user when ambiguity is detected (e.g., multiple matches for "the Coventry game")

**Agentic Loop** (`process_with_tools_streaming`):
- Claude receives schema, sample data (3 rows/table), and few-shot examples in `AGENTIC_SYSTEM_PROMPT`
- Iterates up to 15 tool-use cycles (`max_iterations=15`)
- SQL execution runs in `ThreadPoolExecutor` (2 workers, named `sql_exec`) with a 60s timeout for Azure SQL
- A background thread sends `heartbeat` SSE events every `HEARTBEAT_INTERVAL=15` seconds to keep Heroku's 55-second response timeout from triggering
- `stop_reason == "tool_use"` → extract tool blocks, execute SQL, feed results back
- `stop_reason == "end_turn"` → emit final text response

**System Prompt Strategy** (`AGENTIC_SYSTEM_PROMPT`):
- Injected sections: `{schema}`, `{domain_glossary}`, `{sample_data}`, `{few_shot_examples}`
- Includes mandatory ambiguity-detection workflow: must run a discovery query first for game-specific questions, then call `ask_clarification` if 2+ matches found
- SQL dialect guidance differs by database: bracket notation for Azure SQL (`[access.fan_id]`), ILIKE for DuckDB/PostgreSQL
- Efficiency instruction: solve in 1-3 queries maximum

**Events Emitted to Frontend** (SSE stream from `process_with_tools_streaming`):
- `thinking_start` / `thinking` / `thinking_end` — extended thinking blocks
- `text` — incremental response text
- `tool_start` — Claude is about to execute SQL (includes query text)
- `tool_result` — SQL result (success/failure, row count, column/data payload)
- `clarification_needed` / `waiting_for_clarification` — ambiguity resolution
- `heartbeat` — keep-alive (every 15s)
- `done` — final event with queries list and conversation_id
- `error` — exception details

**Learning Integration**:
- After successful queries, `FewShotStore` saves NL→SQL pairs keyed by `database_id` to RDS `learned_queries` table
- On next query, up to 5 similar examples are retrieved and injected into `{few_shot_examples}` using weighted similarity scoring from `query_intelligence.py`

**Client Instantiation** (in `LLMService.__init__`):
```python
self._client = anthropic.Anthropic(api_key=self._settings.anthropic_api_key)
```
Synchronous client (not async) — streaming generator runs in sync context, called from FastAPI `StreamingResponse`.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[natural-language-sql]], [[sse-streaming]], [[learning-store]]
**Technologies often used with**: [[fastapi]], [[sse]], [[postgresql]], [[duckdb]]
