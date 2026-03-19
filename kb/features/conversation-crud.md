# Conversation CRUD

**uses**: [[fastapi]], [[postgresql]], [[psycopg2]], [[react-hooks]], [[typescript]]

---

## Overview

Full CRUD management for named conversations stored in RDS PostgreSQL, with a parallel in-memory LRU store for active LLM context. Conversations are user-scoped (JWT auth required), auto-titled from the first message, and listed/deleted in the sidebar. A dual-storage model keeps RDS as the persistence layer while `ConversationStore` (in-memory) manages LLM context.

**Key characteristics**:
- Dual storage: RDS for persistence, `ConversationStore` (OrderedDict LRU) for LLM history
- Auto-title: first 50 chars of user's first message (+ "..." if truncated)
- Max 100 in-memory conversations with LRU eviction (MAX_CONVERSATIONS = 100)
- Max 50 messages per in-memory conversation (MAX_MESSAGES_PER_CONVERSATION = 50)
- Sorted by `updated_at DESC`, limited to 50 conversations per list query

---

## File Structure

```
backend/app/
  api/
    conversation_routes.py     # REST endpoints: CRUD + message listing
  services/
    app_data.py                # AppDataService — psycopg2 pool CRUD
    conversations.py           # ConversationStore — in-memory LRU for LLM context
frontend/src/
  services/
    api.ts                     # getConversations(), deleteConversation(), getConversation()
  components/
    SidebarTabs.tsx            # ChatsList component — conversation list and delete
```

---

## Implementation Patterns

### 1. REST API (conversation_routes.py)

All routes require `get_current_user` dependency (JWT auth).

**Endpoints**:
- `GET /conversations` → `ConversationListResponse` — user's conversations sorted by `updated_at DESC`, limit 50
- `POST /conversations` → `ConversationModel` — body: `{"title": "New Chat"}` (optional)
- `GET /conversations/{id}` → `ConversationWithMessages` — includes all messages
- `PATCH /conversations/{id}` → `MessageResponse` — body: `{"title": "..."}` update title
- `DELETE /conversations/{id}` → `MessageResponse` — cascade deletes messages
- `GET /conversations/{id}/messages` → `List[MessageModel]` — messages only

**User scoping**: `get_conversation(conversation_id, user_id)` always includes `WHERE user_id = %s`. DELETE checks ownership before deleting.

### 2. AppDataService — PostgreSQL Persistence (app_data.py)

**`create_conversation(user_id, title)`**:
```sql
INSERT INTO conversations (user_id, title)
VALUES (%s, %s)
RETURNING id, user_id, title, created_at, updated_at
```

**`get_conversations(user_id, limit=50)`**:
```sql
SELECT id, user_id, title, created_at, updated_at
FROM conversations WHERE user_id = %s
ORDER BY updated_at DESC LIMIT %s
```

**`delete_conversation(conversation_id, user_id)`**:
```sql
DELETE FROM conversations WHERE id = %s AND user_id = %s
```
Messages cascade-deleted via FK constraint in `rds_schema.sql`.

**`add_message(conversation_id, role, content, metadata)`**:
- Inserts into `messages` table
- Updates `conversations.updated_at = NOW()` in same transaction
- `metadata` JSON-serialized as string

**`get_all_conversations_admin(limit=200)`**: Joins `conversations` + `app_users` + message count subquery — admin-only, no user_id filter.

**Connection pattern**: Each method calls `_get_connection()` (returns from pool), does work, calls `_put_connection()` in `finally` block. Rollback on exception.

### 3. ConversationStore — In-Memory LRU (conversations.py)

**Purpose**: Maintains LLM conversation history across requests (Claude needs prior turns for context). Separate from RDS to avoid latency overhead on every streaming token.

**Constants**:
```python
MAX_CONVERSATIONS = 100
MAX_MESSAGES_PER_CONVERSATION = 50
```

**`ConversationStore`**: `OrderedDict[UUID, Conversation]` — LRU via `move_to_end()` on access, `popitem(last=False)` on eviction.

**`get_history_for_llm(max_messages=20)`** — formats for Claude API:
```python
[{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
```
For assistant messages with executed queries, appends summary: `"[Queries executed: SELECT ...(...rows); ...]"`.

**Global singleton**: `conversation_store = ConversationStore()` — module-level instance.

### 4. Stream Route Integration (routes.py)

In `stream_chat()`, the dual-storage write pattern:
1. Verify JWT → get `user_id`
2. Check if `chat_request.conversation_id` belongs to user (RDS lookup)
3. If no conversation: `app_data.create_conversation(user_id, title)` — title = first 50 chars of message
4. Save user message: `app_data.add_message(pg_conversation_id, "user", message)`
5. Get in-memory: `conversation_store.get_or_create(chat_request.conversation_id)`
6. Get LLM history: `conversation.get_history_for_llm(max_messages=10)`
7. After done event: save assistant response to both RDS and in-memory store

---

## Dependencies

**Backend Python packages**:
- `psycopg2` (with pool) — connection pooling for RDS

**Database schema** (rds_schema.sql):
```sql
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES app_users(id) ON DELETE CASCADE,
    title VARCHAR(500) NOT NULL DEFAULT 'New Chat',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL,    -- 'user' or 'assistant'
    content TEXT NOT NULL,
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## Error Handling

- `get_conversation()` without ownership: returns None → HTTP 404 "Conversation not found"
- DB unavailable: `AppDataService.is_available` check → HTTP 503 "Data service unavailable"
- In-memory eviction: LRU silently evicts oldest conversation when `len > MAX_CONVERSATIONS`
- Message trim: in-memory keeps only last 50 messages per conversation

---

## ### db-chat-nl-master Implementation

- Auto-title on stream: conversation created with `message[:50] + "..."` as title inside `stream_chat()`
- Sidebar shows date relative to now: "Today", "Yesterday", "X days ago", or locale date
- Delete uses `confirm()` dialog in UI before calling `DELETE /conversations/{id}`
- Admin view loads up to 200 conversations across all users via `getAdminConversations(200)`
- Conversation list refreshes on `refreshTrigger` prop change (incremented after new chat)
