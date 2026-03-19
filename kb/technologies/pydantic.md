# Pydantic

**Category**: Library / Data Validation
**Website**: https://docs.pydantic.dev
**Documentation**: https://docs.pydantic.dev/latest

---

## Overview

Pydantic is used for two distinct roles in this project: configuration management via `pydantic_settings.BaseSettings` (all environment variables), and request/response schema validation for the FastAPI API layer.

---

## db-chat-nl-master Implementation

**Role**: Application settings (env vars) and API schema validation.

**Files**:
- `backend/app/core/config.py` — `Settings(BaseSettings)`: all environment variable definitions with defaults and descriptions
- `backend/app/schemas/chat.py` — API request/response models: `ChatMessage`, `ChatRequest`, `ChatResponse`, `QueryResult`, `TaskStatusResponse`, `ConversationHistory`
- `backend/app/models/database.py` — data layer models: `ColumnInfo`, `TableInfo`, `DatabaseSchema`

**Settings Model** (`config.py`):
- Uses `pydantic_settings.BaseSettings` (separate package from pydantic v2)
- Reads from `.env` file (`env_file = ".env"`, `case_sensitive = False`)
- Cached via `@lru_cache` on `get_settings()` — single instance throughout the app
- Key fields with defaults: `anthropic_model="claude-opus-4-20250514"`, `anthropic_max_tokens=16000`, `thinking_budget_tokens=5000`, `db_mode="duckdb"`, `max_query_results=1000`
- Required field (no default): `anthropic_api_key: str = Field(...)`

**API Schema Models** (`schemas/chat.py`):
- `QueryResult` — columns, rows, row_count, execution_time_ms, truncated (bool), error (Optional[str]); has `is_success` property and `to_markdown_table()` method
- `ChatRequest` — message (max_length=2000), conversation_id (Optional[UUID])
- `ChatResponse` — conversation_id (UUID), message (ChatMessage), task_id (Optional[UUID]), is_async (bool)
- Uses `UUID = Field(default_factory=uuid4)` for ID auto-generation

**Pydantic v2 Usage**: `ChatMessage.model_rebuild()` called at module bottom to resolve forward reference `Optional["QueryResult"]` in the `ChatMessage` model.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[natural-language-sql]], [[authentication]]
**Technologies often used with**: [[fastapi]], [[postgresql]]
