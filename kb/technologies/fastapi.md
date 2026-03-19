# FastAPI

**Category**: Framework
**Website**: https://fastapi.tiangolo.com
**Documentation**: https://fastapi.tiangolo.com/docs

---

## Overview

FastAPI is the Python web framework serving all API endpoints in this project. It handles REST routes, SSE streaming, dependency injection for auth, static file serving for the React SPA, and lifespan-based service initialization.

---

## db-chat-nl-master Implementation

**Role**: HTTP server, route definitions, SSE delivery, dependency injection, SPA hosting.

**Files**:
- `backend/app/main.py` — `create_app()` factory, lifespan handler, CORS, router registration, SPA fallback
- `backend/app/api/routes.py` — core chat, database, S3, and task endpoints
- `backend/app/api/auth_routes.py` — `/auth/login`, `/auth/register`, `/auth/me`, `/auth/logout`
- `backend/app/api/conversation_routes.py` — `/conversations` CRUD
- `backend/app/api/admin_routes.py` — `/admin/conversations`, `/admin/users` (requires admin)
- `backend/app/core/config.py` — `Settings` via `pydantic_settings.BaseSettings`

**App Factory Pattern** (`create_app` in `main.py`):
- `FastAPI(title=..., version=..., docs_url="/api/docs", redoc_url="/api/redoc", openapi_url="/api/openapi.json", lifespan=lifespan)`
- CORS: `allow_origins=settings.cors_origins` (defaults to `["*"]`), `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]`
- All routers registered under `settings.api_prefix` (default `/api/v1`)

**Lifespan Handler** (replaces `@app.on_event`):
- Initializes `ThreadedConnectionPool(minconn=1, maxconn=5)` for RDS if `POSTGRES_HOST` is set
- Selects database service based on `DB_MODE`: `azure` → `AzureSQLDatabaseService`, `postgres` → `PostgresDatabaseService`, default → `DatabaseService` (DuckDB)
- Stores all services in `app.state`: `db_service`, `llm_service`, `chat_service`, `app_db_pool`
- On shutdown: `app_db_pool.closeall()`

**SSE Endpoint** (`POST /api/v1/chat/stream` in `routes.py`):
- Returns `StreamingResponse(generate_events(), media_type="text/event-stream")`
- Headers: `Cache-Control: no-cache`, `Connection: keep-alive`, `X-Accel-Buffering: no` (disables nginx buffering)
- Auth is optional: reads `Authorization: Bearer <token>` header, resolves user_id if valid

**Static File Serving** (SPA hosting):
- Mounts `backend/static/assets` at `/assets`
- Wildcard route `/{full_path:path}` returns `index.html` for non-`api/` paths

**Configuration** (`Settings` in `config.py`):
- `api_prefix: str = "/api/v1"`
- `app_name: str = "DB Chat NL"`, `app_version: str = "1.0.0"`
- Loaded from `.env` file via `pydantic_settings.BaseSettings`
- Cached via `@lru_cache` on `get_settings()`

**Deployment**: Heroku Procfile runs `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[sse-streaming]], [[authentication]], [[conversation-crud]], [[admin-panel]]
**Technologies often used with**: [[pydantic]], [[psycopg2]], [[anthropic-claude]], [[sse]]
