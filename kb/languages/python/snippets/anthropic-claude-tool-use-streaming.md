# Claude Tool-Use Streaming Loop with Heartbeat

**Language**: python
**Technology**: anthropic-claude
**Feature**: natural-language-sql
**Source project**: db-chat-nl-master
**Key files**: backend/app/services/llm.py, backend/app/api/routes.py

---

## Overview

Demonstrates a complete agentic streaming loop where Claude autonomously executes SQL
queries via Tool Use, streams thinking blocks and text tokens in real-time, and emits
periodic heartbeat events to prevent the host platform (Heroku) from terminating idle
SSE connections. SQL execution runs on a `ThreadPoolExecutor` so the generator can yield
heartbeats while waiting for slow database queries.

This pattern applies to any multi-turn LLM agent that needs to: (a) stream output token
by token, (b) execute tool calls synchronously mid-stream, and (c) keep long-lived HTTP
connections alive on platforms with strict timeout policies.

## Code

```python
# backend/app/services/llm.py

import json
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Callable, Generator, Any

import anthropic

# Thread pool for SQL execution with heartbeat
_sql_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="sql_exec")

# Heartbeat interval in seconds (Heroku timeout is 55s, so keep it well under)
HEARTBEAT_INTERVAL = 15

SQL_TOOLS = [
    {
        "name": "execute_sql",
        "description": "Execute a SQL query against the database. Only SELECT queries allowed.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The SQL SELECT query to execute."},
                "reasoning": {"type": "string", "description": "Why you're running this query"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "ask_clarification",
        "description": "Ask the user to clarify when there are multiple possible interpretations.",
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "options": {"type": "array", "items": {"type": "string"}},
                "context": {"type": "string"}
            },
            "required": ["question", "options"]
        }
    }
]


def process_with_tools_streaming(
    self,
    user_question: str,
    schema: DatabaseSchema,
    execute_sql_func: Callable[[str], QueryResult],
    conversation_history: list[dict[str, str]] | None = None,
    sample_data: dict[str, list[dict]] | None = None,
    max_iterations: int = 15,
    database_id: str | None = None,
    database_type: str | None = None
) -> Generator[dict[str, Any], None, None]:
    """
    Agentic tool-use streaming loop. Yields SSE-ready event dicts.

    Event types: thinking_start, thinking, thinking_end, text,
                 tool_start, tool_result, heartbeat, clarification_needed,
                 waiting_for_clarification, error, done
    """
    few_shot_store = get_few_shot_store(database_id=database_id, database_type=database_type)
    similar_examples = few_shot_store.get_similar_examples(user_question, max_examples=3)

    system_prompt = AGENTIC_SYSTEM_PROMPT.format(
        schema=schema.to_schema_string(),
        domain_glossary=few_shot_store.get_glossary(),
        sample_data=format_sample_data(sample_data),
        few_shot_examples=format_few_shot_examples(similar_examples)
    )

    messages = list(conversation_history or [])
    messages.append({"role": "user", "content": user_question})
    executed_queries: list[dict] = []
    successful_sql = None
    successful_metrics = {}

    for iteration in range(max_iterations):
        api_params = {
            "model": self._settings.anthropic_model,
            "max_tokens": self._settings.anthropic_max_tokens,
            "system": system_prompt,
            "tools": SQL_TOOLS,
            "messages": messages,
        }

        # Extended thinking: full budget on first iteration, reduced on retries
        if self._settings.enable_extended_thinking:
            thinking_budget = (
                self._settings.thinking_budget_tokens if iteration == 0
                else max(1024, self._settings.thinking_budget_tokens // 4)
            )
            api_params["thinking"] = {"type": "enabled", "budget_tokens": thinking_budget}

        # Stream the response, yielding events as tokens arrive
        with self._client.messages.stream(**api_params) as stream:
            collected_content = []
            is_thinking = False

            for event in stream:
                if event.type == "content_block_start":
                    block_type = getattr(event.content_block, "type", None)
                    if block_type == "thinking":
                        is_thinking = True
                        yield {"type": "thinking_start"}
                    elif block_type == "text":
                        is_thinking = False
                    elif block_type == "tool_use":
                        is_thinking = False

                elif event.type == "content_block_delta":
                    if hasattr(event.delta, "thinking"):
                        yield {"type": "thinking", "content": event.delta.thinking}
                    elif hasattr(event.delta, "text"):
                        yield {"type": "text", "content": event.delta.text}

                elif event.type == "content_block_stop":
                    if is_thinking:
                        yield {"type": "thinking_end"}
                        is_thinking = False

            response = stream.get_final_message()

        if response.stop_reason == "tool_use":
            assistant_content = response.content
            tool_results = []

            for block in assistant_content:
                if block.type != "tool_use":
                    continue

                tool_name = block.name
                tool_input = block.input
                tool_use_id = block.id

                if tool_name == "execute_sql":
                    sql_query = tool_input.get("query", "")
                    yield {
                        "type": "tool_start",
                        "tool": "execute_sql",
                        "query": sql_query,
                        "reasoning": tool_input.get("reasoning", "")
                    }

                    # Submit SQL to thread pool; poll with heartbeats
                    future = _sql_executor.submit(execute_sql_func, sql_query)
                    result = None
                    while result is None:
                        try:
                            result = future.result(timeout=HEARTBEAT_INTERVAL)
                        except FuturesTimeoutError:
                            # Keep SSE connection alive during long queries
                            yield {"type": "heartbeat"}

                    if result.error:
                        yield {"type": "tool_result", "query": sql_query,
                               "success": False, "error": result.error}
                        tool_results.append({
                            "type": "tool_result", "tool_use_id": tool_use_id,
                            "content": f"Error: {result.error}", "is_error": True
                        })
                    else:
                        successful_sql = sql_query
                        successful_metrics = {
                            "execution_time_ms": result.execution_time_ms,
                            "row_count": result.row_count
                        }
                        yield {
                            "type": "tool_result", "query": sql_query,
                            "success": True, "rows": result.row_count,
                            "time_ms": result.execution_time_ms,
                            "columns": result.columns,
                            "data": serialize_rows(result.rows[:20])
                        }
                        tool_results.append({
                            "type": "tool_result", "tool_use_id": tool_use_id,
                            "content": self._format_query_result(result)
                        })
                        executed_queries.append({
                            "query": sql_query, "success": True,
                            "rows": result.row_count, "time_ms": result.execution_time_ms
                        })

                elif tool_name == "ask_clarification":
                    question = tool_input.get("question", "")
                    options = tool_input.get("options", [])
                    yield {
                        "type": "clarification_needed",
                        "question": question,
                        "options": options,
                        "context": tool_input.get("context", "")
                    }
                    tool_results.append({
                        "type": "tool_result", "tool_use_id": tool_use_id,
                        "content": "Clarification request sent to user."
                    })
                    messages.append({"role": "assistant", "content": assistant_content})
                    messages.append({"role": "user", "content": tool_results})
                    yield {"type": "waiting_for_clarification",
                           "question": question, "options": options}
                    yield {"type": "done", "queries": executed_queries,
                           "needs_clarification": True}
                    return

            messages.append({"role": "assistant", "content": assistant_content})
            messages.append({"role": "user", "content": tool_results})

        else:
            # Claude finished — persist successful NL→SQL pair for future few-shot use
            if successful_sql:
                few_shot_store.add_example(
                    question=user_question,
                    sql=successful_sql,
                    success=True,
                    **successful_metrics
                )
            yield {"type": "done", "queries": executed_queries}
            return

    yield {"type": "error", "message": "Max iterations reached"}
    yield {"type": "done", "queries": executed_queries}
```

## How It Works

1. **System prompt assembly**: The prompt is built dynamically from schema, a domain
   glossary, sample rows, and few-shot examples retrieved from the learning store.

2. **Extended thinking budget**: First iteration gets the full token budget
   (`thinking_budget_tokens`) for complex reasoning. Retry iterations get 25% of that
   (minimum 1024) since they only need to fix a SQL error — not re-reason from scratch.

3. **Streaming event fan-out**: The `messages.stream()` context manager streams raw
   Anthropic SDK events. The code converts them into a simplified event vocabulary
   (`thinking_start`, `thinking`, `thinking_end`, `text`) that the frontend consumes
   directly via SSE.

4. **Heartbeat during SQL execution**: SQL runs on `_sql_executor` (ThreadPoolExecutor).
   The generator calls `future.result(timeout=HEARTBEAT_INTERVAL)` in a loop, yielding
   `{"type": "heartbeat"}` on each timeout. Heroku's 55-second response timeout is
   avoided by keeping the SSE stream active with these 15-second heartbeats.

5. **Clarification short-circuit**: When Claude calls `ask_clarification`, the generator
   yields `clarification_needed`, then `waiting_for_clarification`, then `done` with
   `needs_clarification: True`, and returns immediately. The user's reply arrives as a
   new SSE request that resumes the conversation.

6. **Few-shot learning**: On successful completion, the NL question + SQL pair is saved
   via `few_shot_store.add_example()` and will appear in future prompts for similar
   questions.

## Usage

```python
# backend/app/api/routes.py — wiring into FastAPI SSE endpoint

from fastapi.responses import StreamingResponse

def generate_events():
    for event in llm_service.process_with_tools_streaming(
        user_question=chat_request.message,
        schema=db_service.get_schema(),
        execute_sql_func=db_service.execute_query,
        conversation_history=history,
        sample_data=db_service.get_all_samples_for_prompt(limit_per_table=3),
        database_id=db_service.database_id,
        database_type=db_service.db_type
    ):
        yield f"data: {json.dumps(event)}\n\n"

return StreamingResponse(
    generate_events(),
    media_type="text/event-stream",
    headers={
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no"  # Disable nginx buffering
    }
)
```

## Related

- Technology: [[anthropic-claude]]
- Technology: [[sse]]
- Technology: [[fastapi]]
- Feature: [[natural-language-sql]]
- Feature: [[sse-streaming]]
- Project: [[db-chat-nl-master]]
