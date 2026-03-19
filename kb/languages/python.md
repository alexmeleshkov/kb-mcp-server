# Python

**Version**: 3.11+
**Ecosystem**: pip / requirements.txt
**Typing**: gradual (type hints used throughout)

---

## Overview

Python is the backend language for [[db-chat-nl-master]]. All server-side logic — FastAPI routing, LLM integration, multi-database abstraction, authentication, and background tasks — is written in Python 3.11+.

---

## Characteristics

**Paradigms**:
- Object-oriented (service classes, ABC-based database hierarchy)
- Functional (generator functions for SSE streaming)
- Procedural (utility functions, schema serializers)

**Strengths**:
- Rapid integration with AI/ML SDKs (Anthropic, etc.)
- Async I/O with asyncio and FastAPI
- Rich ecosystem for database drivers (psycopg2, duckdb, python-tds)

**Weaknesses**:
- GIL limits true multi-threading (mitigated with ThreadPoolExecutor for SQL execution)
- Dynamic typing requires discipline for large codebases

**Learning Curve**: medium
**Community Size**: very-large
**Job Market**: excellent

---

## Conventions & Style

### Naming Conventions

Service classes use PascalCase; module-level singletons use `snake_case` with a leading underscore for the private instance and a public getter function:

```python
_auth_service: Optional[AuthService] = None

def get_auth_service(db_pool=None) -> Optional[AuthService]: ...
def init_auth_service(db_pool) -> AuthService: ...
```

Enum values use SCREAMING_SNAKE_CASE (`TaskStatus.PENDING`, `MessageRole.USER`).

### Code Style

- All modules start with a docstring describing purpose
- Type annotations on all function signatures
- `Optional[T]` used for nullable returns; no bare `None` type hints
- `@dataclass` for pure data containers (`Task`, `ColumnInfo`, `TableInfo`, `DatabaseSchema`)
- `BaseModel` (Pydantic) for API request/response schemas

### Best Practices

- Settings loaded via `pydantic_settings.BaseSettings` with `@lru_cache` on the factory function (`get_settings()`)
- `@asynccontextmanager` lifespan pattern for FastAPI startup/shutdown (replaces deprecated `on_event`)
- Connection pool acquired with `getconn()`/`putconn()` in `try/finally` blocks — never leaked
- `ThreadPoolExecutor` used for blocking SQL calls within async SSE generators to avoid blocking the event loop

---

## Package Management

**Primary Tool**: pip with `requirements.txt`

```bash
pip install -r backend/requirements.txt
```

Pin ranges used (e.g., `fastapi>=0.109.0`) rather than exact versions.

**Key packages** (from `backend/requirements.txt`):
- `fastapi>=0.109.0` — web framework
- `uvicorn[standard]>=0.27.0` — ASGI server
- `pydantic[email]>=2.5.0` + `pydantic-settings>=2.1.0` — validation and config
- `duckdb>=1.0.0` — local/default database mode
- `anthropic>=0.40.0` — Claude API client
- `psycopg2-binary>=2.9.0` — RDS PostgreSQL connection pool
- `PyJWT>=2.8.0` + `bcrypt>=4.1.0` — authentication
- `python-tds>=1.15.0` — Azure SQL Server
- `boto3>=1.34.0` — S3 file loading
- `pytest>=7.4.0` + `pytest-asyncio>=0.23.0` + `httpx>=0.26.0` — testing

---

## Common Patterns

### Abstract Base Class for Database Abstraction

`backend/app/services/database_base.py` defines `BaseDatabaseService(ABC)` with abstract methods `test_connection`, `get_schema`, `execute_query`, `get_loaded_tables`, `get_sample_data`, and `get_all_samples_for_prompt`. Concrete implementations: `DatabaseService` (DuckDB), `AzureSQLDatabaseService`, `PostgresDatabaseService`. Selected at startup in `main.py` via `settings.db_mode`.

### Generator-Based SSE Streaming

LLM responses in `backend/app/services/llm.py` are yielded as a Python generator that the FastAPI route wraps in `StreamingResponse`. Each `yield` emits a `data: {...}\n\n` SSE frame with a typed `type` field (`thinking_start`, `thinking`, `text`, `tool_start`, `tool_result`, `heartbeat`, `done`).

### ThreadPoolExecutor + Heartbeat for Long SQL

`llm.py` uses a module-level `ThreadPoolExecutor(max_workers=2)` to run blocking SQL via `executor.submit(db_service.execute_query, sql)`. A 15-second heartbeat (`yield 'data: {"type":"heartbeat"}\n\n'`) fires in the generator loop to prevent Heroku's 55-second response timeout from triggering. `HEARTBEAT_INTERVAL = 15` is defined at module level.

### Singleton with Double-Checked Locking

`TaskManager` in `backend/app/services/tasks.py` uses `__new__` with `threading.Lock()` and a double-checked lock pattern to ensure a single `_tasks: dict[UUID, Task]` is shared across requests. Cleanup interval: 3600s; max task age: 86400s.

### psycopg2 Connection Pool Pattern

`AppDataService` and `AuthService` both accept a pool object at `__init__` and call `pool.getconn()` / `pool.putconn(conn)` in `_get_connection()` / `_put_connection()` helpers, wrapped in `try/finally` to guarantee pool return even on exception. Pool configured in `main.py` lifespan: `ThreadedConnectionPool(minconn=1, maxconn=5, ...)`.

### Pydantic Settings with lru_cache

```python
@lru_cache
def get_settings() -> Settings:
    return Settings()
```

`Settings` inherits `BaseSettings`, reads from `.env` via `env_file = ".env"`. Fields use `Field(...)` for required values (e.g., `anthropic_api_key`) and `Field(default=...)` for optional ones. `case_sensitive = False`.

---

## Testing

**Recommended Framework**: pytest + pytest-asyncio

`backend/tests/test_api.py` uses FastAPI's `TestClient` for integration tests. `backend/scripts/test_chat.py` uses `httpx` to run smoke tests against the live streaming endpoint, consuming SSE frames line-by-line.

---

## Performance Tips

1. **Lazy schema loading**: Database schema is not loaded at startup (`_loaded_tables` starts empty). It is fetched on the first query request to avoid slow S3 scans during Heroku cold start — noted in `main.py` lifespan comments.

2. **In-memory DuckDB mode**: `duckdb_in_memory=True` in config avoids file lock contention on Heroku ephemeral filesystem. Default is `False` (file-based).

3. **Row serialization**: `serialize_value()` in `llm.py` converts `datetime`, `date`, `Decimal`, and `bytes` to JSON-safe types before streaming results — avoids `json.dumps` failures mid-stream.

---

## Common Libraries by Domain

**Web Frameworks**:
- `fastapi` — main API framework with dependency injection, `StreamingResponse`, `StaticFiles`
- `uvicorn` — ASGI server (production: uvicorn managed by Heroku `Procfile`)

**Databases**:
- `psycopg2-binary` — raw PostgreSQL driver (no ORM); used for RDS app data and optional PG data mode
- `duckdb` — embedded analytical DB for JSON/Parquet files
- `python-tds` (pytds) — Azure SQL Server with SOCKS5 proxy via QuotaGuard
- `boto3` — S3 file listing and download

**AI/ML**:
- `anthropic` — Claude API with tool use, extended thinking, streaming (`anthropic>=0.40.0`)

**Auth / Security**:
- `PyJWT` — HS256 token generation and verification
- `bcrypt` — password hashing in `AuthService.hash_password()` / `verify_password()`

**Config / Validation**:
- `pydantic` + `pydantic-settings` — `Settings` class, request/response schemas (`ChatMessage`, `QueryResult`, `ChatRequest`, etc.)

**Testing**:
- `pytest` + `pytest-asyncio` — unit/integration tests
- `httpx` — HTTP client for smoke tests against SSE endpoints

---

## Related

**Technologies in this language**: [[fastapi]], [[anthropic-claude]], [[postgresql]], [[duckdb]], [[jwt]], [[bcrypt]], [[psycopg2]], [[pydantic]]
**Projects using this**: [[db-chat-nl-master]]
**Code snippets**: See `snippets/python/`
