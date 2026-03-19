# FastAPI SSE Streaming Endpoint with Optional JWT Auth and Dual Conversation Storage

**Language**: python
**Technology**: fastapi
**Feature**: sse-streaming
**Source project**: db-chat-nl-master
**Key files**: backend/app/api/routes.py, backend/app/services/conversations.py

---

## Overview

A FastAPI route that streams Server-Sent Events for a chat endpoint. It demonstrates:
optional JWT authentication extracted manually from a `Header` parameter (not via
`Depends` — to avoid blocking the SSE response), dual conversation management (an
in-memory LRU store for LLM context + PostgreSQL for persistence), and nginx buffering
disabled via `X-Accel-Buffering: no`.

This pattern applies when you want SSE on a FastAPI endpoint that must work both for
anonymous users (no token) and authenticated users (with token), while persisting
messages only for the authenticated path.

## Code

```python
# backend/app/api/routes.py (streaming endpoint only)

import json
from uuid import UUID, uuid4
from typing import Optional

from fastapi import APIRouter, Request, Header
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ..services.auth import get_auth_service
from ..services.app_data import get_app_data_service
from ..services.conversations import conversation_store
from ..core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[UUID] = None


@router.post("/chat/stream")
async def stream_chat(
    request: Request,
    chat_request: ChatRequest,
    authorization: Optional[str] = Header(None)
    # NOTE: Not using Depends(get_current_user) — that would require auth.
    # Here auth is optional: anonymous users can stream, authenticated users get persistence.
):
    """
    Stream chat response via SSE.

    Two conversation layers:
    - In-memory (conversation_store): holds LLM message history, always available
    - PostgreSQL (app_data): persistent storage, only when user is authenticated

    Events emitted: text, thinking_start, thinking, thinking_end,
                    tool_start, tool_result, heartbeat, clarification_needed,
                    waiting_for_clarification, error, done
    """
    llm_service = request.app.state.llm_service
    db_service = request.app.state.db_service

    # ---- Optional JWT auth (manual extraction, not Depends) ----
    user_id = None
    auth_service = get_auth_service()
    app_data = get_app_data_service()

    if authorization and auth_service:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            payload = auth_service.verify_token(parts[1])
            if payload:
                user_id = payload.get('user_id')

    # ---- PostgreSQL conversation (authenticated path only) ----
    pg_conversation_id = None
    if user_id and app_data:
        if chat_request.conversation_id:
            existing = app_data.get_conversation(
                str(chat_request.conversation_id), user_id
            )
            if existing:
                pg_conversation_id = str(chat_request.conversation_id)

        if not pg_conversation_id:
            # Auto-create conversation titled from the first message
            title = (
                chat_request.message[:50] + "..."
                if len(chat_request.message) > 50
                else chat_request.message
            )
            new_conv = app_data.create_conversation(user_id, title)
            if new_conv:
                pg_conversation_id = new_conv['id']

        if pg_conversation_id:
            app_data.add_message(pg_conversation_id, "user", chat_request.message)

    # ---- In-memory conversation (always — provides LLM context window) ----
    conversation = conversation_store.get_or_create(chat_request.conversation_id)
    history = conversation.get_history_for_llm(max_messages=10)
    conversation.add_message(role="user", content=chat_request.message)

    # ---- Generator that drives the SSE stream ----
    def generate_events():
        full_response = ""
        executed_queries = []

        try:
            schema = db_service.get_schema()
            sample_data = db_service.get_all_samples_for_prompt(limit_per_table=3)
            db_type = getattr(db_service, 'db_type', 'unknown')
            db_id = getattr(db_service, 'database_id', db_type)

            for event in llm_service.process_with_tools_streaming(
                user_question=chat_request.message,
                schema=schema,
                execute_sql_func=db_service.execute_query,
                conversation_history=history,
                sample_data=sample_data,
                database_id=db_id,
                database_type=db_type
            ):
                # Accumulate response text for PostgreSQL persistence
                if event.get("type") == "text":
                    full_response += event.get("content", "")
                elif event.get("type") == "tool_result":
                    executed_queries.append(event)
                elif event.get("type") == "done":
                    # Inject the canonical conversation_id into the done event
                    final_conv_id = pg_conversation_id or str(conversation.id)
                    event["conversation_id"] = final_conv_id

                    # Persist to in-memory store
                    conversation.add_message(
                        role="assistant",
                        content=full_response,
                        executed_queries=executed_queries
                    )
                    # Persist to PostgreSQL (authenticated users only)
                    if pg_conversation_id and app_data:
                        app_data.add_message(pg_conversation_id, "assistant", full_response)

                yield f"data: {json.dumps(event)}\n\n"

        except Exception as e:
            import traceback
            logger.error(f"Stream error: {e}\n{traceback.format_exc()}")
            final_conv_id = pg_conversation_id or str(conversation.id)
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'queries': [], 'conversation_id': final_conv_id})}\n\n"

    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Critical: prevents nginx from buffering SSE
        }
    )
```

## How It Works

1. **Manual auth extraction**: `authorization: Optional[str] = Header(None)` reads the
   raw `Authorization` header. The route splits it into `Bearer <token>` and calls
   `auth_service.verify_token()`. Using `Header(None)` rather than
   `Depends(get_current_user)` means the route does not reject unauthenticated requests
   — `user_id` simply stays `None`.

2. **Dual conversation stores**: Two parallel systems track conversation state:
   - `conversation_store` (in-memory LRU): holds the last N messages for LLM context.
     Fast, always available, ephemeral — survives only as long as the process lives.
   - `app_data` + PostgreSQL: persistent, survives restarts, only populated when a valid
     JWT is present.
   The `done` event always contains `conversation_id`; it points to the PostgreSQL ID
   when available, falling back to the in-memory UUID.

3. **Auto-conversation creation**: When an authenticated user sends a message without a
   `conversation_id`, a new PostgreSQL conversation is auto-created with the first 50
   characters of the message as the title. This avoids a separate "create conversation"
   API call from the frontend.

4. **`X-Accel-Buffering: no`**: Without this header, nginx (which proxies Heroku dynos)
   buffers the entire SSE stream until the response is complete, defeating the real-time
   effect. This header tells nginx to pass each chunk through immediately.

5. **Error recovery in generator**: The `except Exception` block inside `generate_events`
   yields an `error` event followed by a `done` event. This ensures the client always
   receives a `done` event even on server errors, allowing the frontend to clean up its
   streaming state.

6. **`StreamingResponse` with generator**: FastAPI's `StreamingResponse` accepts a
   sync generator (`def generate_events()`) because the LLM service uses a synchronous
   Anthropic client. An `async def` generator would require an async Anthropic client.

## Usage

```python
# frontend call — from services/api.ts:
await fetch('/api/v1/chat/stream', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`,   // optional
  },
  body: JSON.stringify({ message, conversation_id }),
});
```

## Related

- Technology: [[fastapi]]
- Technology: [[sse]]
- Technology: [[jwt]]
- Technology: [[postgresql]]
- Feature: [[sse-streaming]]
- Feature: [[conversation-crud]]
- Project: [[db-chat-nl-master]]
