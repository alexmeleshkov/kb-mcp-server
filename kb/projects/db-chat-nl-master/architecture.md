# Architecture

> **Purpose**: Document WHY behind architectural choices and system design.
> Focus on decisions that inform structural patterns during generation.

## Architecture Pattern

**Pattern**: Layered

**Why chosen**:
- Clear separation between API layer, service layer, and data access layer makes the backend testable and swappable (database backends are hot-swappable via `DB_MODE` env var)
- React frontend is a standalone SPA compiled into the backend's static directory, eliminating cross-origin complexity in production
- Synchronous service singletons initialized at startup keep Heroku single-worker deployments simple (no shared state problems)

**Trade-offs**:
- Advantage: Each layer has a single responsibility — routes delegate to services, services own business logic, database services own query execution
- Advantage: Multi-database support (DuckDB / PostgreSQL / Azure SQL) added without touching routes or LLM code
- Limitation: In-memory conversation store (LRU eviction) is not shared across multiple Heroku dynos; SSE streaming ties a request to one process
- Limitation: Singleton service pattern means horizontal scaling requires session affinity or a shared cache (Redis)

---

## Project Structure

### Directory Tree

```
db-chat-nl-master/
├── backend/                     # Python/FastAPI backend
│   ├── app/
│   │   ├── main.py              # App factory + lifespan service init
│   │   ├── api/                 # Route handlers
│   │   │   ├── routes.py        # Chat, health, DB, S3 endpoints
│   │   │   ├── auth_routes.py   # JWT register/login/me
│   │   │   ├── conversation_routes.py  # CRUD for saved conversations
│   │   │   └── admin_routes.py  # Admin-only conversation + user views
│   │   ├── core/
│   │   │   ├── config.py        # Pydantic-settings env config
│   │   │   └── logging.py       # Structured logging setup
│   │   ├── models/
│   │   │   └── database.py      # ColumnInfo, TableInfo, DatabaseSchema dataclasses
│   │   ├── schemas/
│   │   │   └── chat.py          # Pydantic request/response models
│   │   └── services/
│   │       ├── llm.py           # Anthropic tool-use loop + SSE streaming
│   │       ├── database.py      # DuckDB service (local JSON + S3)
│   │       ├── database_azure.py  # Azure SQL Server via pytds + SOCKS proxy
│   │       ├── database_pg.py   # PostgreSQL via psycopg2
│   │       ├── database_base.py # Abstract base class for all DB services
│   │       ├── auth.py          # bcrypt + PyJWT auth service
│   │       ├── app_data.py      # PostgreSQL conversations + learned queries
│   │       ├── conversations.py # In-memory LRU conversation store
│   │       ├── chat.py          # Chat orchestration service
│   │       ├── learning_store.py  # SQL query pattern learning (RDS-backed)
│   │       ├── query_intelligence.py  # QueryCache, FewShotStore, QueryValidator
│   │       ├── tasks.py         # Background task manager (singleton + threads)
│   │       └── ipswich_examples.py  # Domain-specific few-shot SQL examples
│   ├── scripts/                 # DB migration and benchmarking utilities
│   ├── static/                  # Built frontend (SPA) served by FastAPI
│   ├── tests/
│   │   └── test_api.py          # FastAPI TestClient endpoint tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                    # React/TypeScript SPA
│   ├── src/
│   │   ├── App.tsx              # Root component, layout, view routing
│   │   ├── components/          # UI components
│   │   │   ├── ChatContainer.tsx  # Chat area with streaming state display
│   │   │   ├── ChatMessage.tsx  # Message rendering with SQL results + CSV export
│   │   │   ├── ChatInput.tsx    # Textarea with schema-aware suggestions
│   │   │   ├── QueryChart.tsx   # Chart.js bar/line/pie for query results
│   │   │   ├── DataViewer.tsx   # Paginated table data viewer
│   │   │   ├── DatabaseInfo.tsx # Schema panel + JSON file upload
│   │   │   ├── SidebarTabs.tsx  # Chats list + admin panel tabs
│   │   │   ├── AuthPage.tsx     # Login form
│   │   │   └── AdminConversationViewer.tsx  # Read-only admin conversation view
│   │   ├── hooks/
│   │   │   ├── useChat.ts       # SSE streaming state machine
│   │   │   ├── useAuth.tsx      # Auth context + JWT token management
│   │   │   ├── useSuggestions.ts  # Schema-driven query autocomplete
│   │   │   └── useQueryHistory.ts  # localStorage query history
│   │   ├── services/
│   │   │   └── api.ts           # Full API client (REST + SSE streaming)
│   │   ├── types/
│   │   │   └── chat.ts          # TypeScript interfaces for all API types
│   │   └── styles/
│   │       └── index.css        # Full app styling (Ipswich Town theme)
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── build.sh                     # Frontend build + copy to backend/static
└── docker-compose.yml           # Backend + frontend containers
```

### Folder Organization

**Backend** (`backend/app`):
- **Purpose**: FastAPI application with layered service architecture
- **Key subdirectories**: `api/` (routes), `services/` (business logic + DB adapters), `models/` (domain dataclasses), `schemas/` (Pydantic I/O)
- **File patterns**: `*_routes.py` for API layers, `database_*.py` for DB adapters, `*_service.py` pattern followed by singleton init functions

**Frontend** (`frontend/src`):
- **Purpose**: React 18 TypeScript SPA
- **Key subdirectories**: `components/` (UI), `hooks/` (state logic), `services/` (API client), `types/` (shared interfaces)
- **File patterns**: `use*.ts` / `use*.tsx` for hooks, `*.tsx` for components, `api.ts` as single API service module

**Scripts** (`backend/scripts`):
- **Purpose**: One-off database migration utilities (Supabase → RDS, JSON → Parquet, benchmarking)
- **Organization**: Standalone scripts, not imported by the application

### File Naming Conventions

- **Routes**: `*_routes.py` — FastAPI router module for a resource domain
- **Hooks**: `use*.ts` / `use*.tsx` — React hooks with state + side effects
- **DB adapters**: `database_*.py` — concrete implementation of `BaseDatabaseService`

**Special files**:
- `app/services/llm.py`: Core LLM service with full Anthropic tool-use streaming loop
- `app/services/ipswich_examples.py`: Domain-specific few-shot SQL examples + glossary

---

## System Components

### High-Level Diagram

```
Browser (React SPA)
       |
       | HTTPS / SSE stream
       |
FastAPI Backend (Heroku)
  ├── auth_routes.py        → AuthService → psycopg2 (RDS PostgreSQL)
  ├── conversation_routes   → AppDataService → psycopg2 (RDS PostgreSQL)
  ├── admin_routes          → AppDataService → psycopg2 (RDS PostgreSQL)
  └── routes.py
        ├── /chat/stream    → LLMService → Anthropic API (Claude Opus 4)
        │                                 ↓ tool calls
        │                   → DatabaseService (DuckDB | Azure SQL | PostgreSQL)
        ├── /database/schema → DatabaseService
        └── /tasks/*        → TaskManager (threading)

External Services:
  Azure SQL Server ←→ pytds + SOCKS5 (QuotaGuard)
  AWS RDS PostgreSQL ←→ psycopg2
  AWS S3 ←→ boto3 (JSON/Parquet files)
  Anthropic API ←→ anthropic SDK
```

---

### Backend (FastAPI)

**Responsibility**: Receives natural language questions, runs Claude's agentic tool-use loop to generate + execute SQL, streams results back via SSE.

**Key subsystems**:
- LLM Service (`llm.py`): Anthropic streaming tool-use loop with heartbeat (15s interval to survive Heroku 55s timeout), extended thinking support, few-shot examples, query cache
- Database Adapters: `BaseDatabaseService` → three concrete implementations (DuckDB, Azure SQL, PostgreSQL), each implementing `execute_query`, `get_schema`, `get_sample_data`
- Auth Service (`auth.py`): bcrypt password hashing + PyJWT token creation/verification against RDS `app_users` table
- App Data Service (`app_data.py`): RDS-backed conversation persistence + learned queries with usage-count ranking
- Query Intelligence (`query_intelligence.py`): LRU query cache (MD5 key), FewShotStore with static + dynamic examples, QueryValidator schema checking

**Technologies**: Python 3.11, FastAPI, Anthropic SDK, psycopg2, pytds, DuckDB, PyJWT, bcrypt, boto3, pydantic-settings

---

### Frontend (React SPA)

**Responsibility**: Renders the chat UI, connects to the SSE stream, displays query results with inline tables and charts, manages auth state.

**Key layers**:
1. Hooks (`hooks/`): `useChat` — full SSE streaming state machine tracking thinking/query/error stages; `useAuth` — React Context with JWT token lifecycle
2. Components (`components/`): `ChatContainer` → `ChatMessage` → `QueryChart` (Chart.js); `SidebarTabs` for conversation list + admin; `ChatInput` with schema-aware autocomplete
3. API client (`services/api.ts`): All REST + SSE calls; typed event union for SSE event stream

**Technologies**: React 18, TypeScript, Vite, Chart.js (react-chartjs-2), react-markdown, remark-gfm

---

### Data Layer

**Responsibility**: Abstracts three different database backends behind a single interface.

**Design approach**: Strategy pattern via `BaseDatabaseService` ABC. Concrete adapter selected at startup via `DB_MODE` env var.

**Key entities**:
- `DatabaseSchema / TableInfo / ColumnInfo`: Domain dataclasses representing schema metadata
- `QueryResult`: Pydantic model for query execution results (columns, rows, execution_time_ms, truncated flag)
- `LearningStore`: Persists successful SQL patterns to RDS; provides keyword-weighted retrieval for few-shot injection

---

## Communication Patterns

### Frontend → Backend

**Protocol**: HTTPS (REST + SSE)

**Patterns**:
1. SSE streaming (`/api/v1/chat/stream`): POST initiates a text/event-stream; events: `thinking_start`, `thinking`, `thinking_end`, `text`, `tool_start`, `tool_result`, `heartbeat`, `clarification_needed`, `waiting_for_clarification`, `done`, `error`
2. REST polling (`/api/v1/tasks/{id}`): Legacy async pattern for long queries started via `/chat`
3. Bearer token auth: All conversation + admin endpoints require `Authorization: Bearer <jwt>`

**Why this approach**:
- SSE over WebSocket avoids Heroku connection limits and is HTTP/1.1-compatible through proxies
- Heartbeat events (every 15s) prevent Heroku's 55-second H12 timeout from terminating streams

---

### Backend → AI (Anthropic)

**Protocol**: HTTPS (streaming)

**Patterns**:
- Tool-use agentic loop: Claude receives schema + sample data + few-shot examples in system prompt, then autonomously calls `execute_sql` and `ask_clarification` tools in a loop until it produces a final response
- Extended thinking: Optional `thinking` budget tokens (5000 default) surfaced to frontend via `thinking_start/end` SSE events
- Heartbeat thread: SQL execution happens in a `ThreadPoolExecutor`; main thread sends heartbeat SSE events every 15 seconds while waiting

---

## Data Architecture

### App Database (RDS PostgreSQL)

```sql
app_users      (id UUID PK, email, password_hash, is_admin, created_at, last_login_at)
conversations  (id UUID PK, user_id FK, title, created_at, updated_at)
messages       (id UUID PK, conversation_id FK, role, content, metadata JSONB, created_at)
learned_queries (id UUID PK, database_id, database_type, question, sql_query,
                 success, execution_time_ms, row_count, error_pattern,
                 usage_count, last_used_at)
```

**Indexes**:
- `conversations.user_id`: user conversation list lookups
- `conversations.updated_at DESC`: recency sorting
- `learned_queries.database_id, usage_count DESC`: few-shot example retrieval

---

### Data Flow: Natural Language Query (streaming)

1. User types question → `useChat.sendUserMessage()` POSTs to `/api/v1/chat/stream`
2. Backend authenticates user (optional), retrieves or creates in-memory + PostgreSQL conversation
3. LLM service calls `process_with_tools_streaming()`: builds system prompt with schema + few-shot examples + sample data
4. Anthropic streaming API starts returning events; each `thinking` / `text` / `tool_use` block is translated to SSE events
5. On `tool_use` (execute_sql): SQL executes in thread pool; heartbeat events sent every 15s to keep stream alive; result returned as `tool_result` SSE event
6. On `tool_use` (ask_clarification): `clarification_needed` SSE event sent; stream pauses (`waiting_for_clarification`); user selects option which re-invokes the endpoint
7. Final `done` event carries `conversation_id`; frontend assembles the full message with inline SQL result tables and chart toggle

---

## API Design

### REST Convention

**Endpoint structure**: `/api/v1/{resource}[/{id}]`

**Response format**:
```json
{ "conversations": [...] }
{ "status": "healthy", "database_connected": true }
```

**Error format**:
```json
{ "detail": "Human-readable error message" }
```

---

### Authentication Flow

1. `POST /api/v1/auth/login` — body: `{email, password}` → returns `{user, access_token}`
2. All authenticated requests — header: `Authorization: Bearer <access_token>`
3. `GET /api/v1/auth/me` — validates token, returns `{id, email, is_admin}`

---

## Design Decisions

### Decision 1: SSE over WebSocket for Streaming

**Context**: Streaming AI responses to browser in real-time; deployment target is Heroku Standard-2X

**Options considered**:
1. WebSocket
2. Server-Sent Events (SSE)
3. Polling for completed results

**Choice**: Server-Sent Events (SSE)

**Rationale**:
- SSE is unidirectional (server → client) which matches the response streaming use case exactly
- Heroku H12 timeout (55s) affects WebSocket connections too; SSE heartbeats are simpler to implement
- SSE is HTTP/1.1-compatible and works through Nginx reverse proxy without special configuration
- `X-Accel-Buffering: no` header disables Nginx response buffering for immediate event delivery

**Implications**:
- Clarification interactions (bidirectional) require closing and reopening the stream; handled via `waiting_for_clarification` event
- Cannot push unsolicited server events (new chat from another session); not a requirement

---

### Decision 2: Multi-Database Adapter Pattern

**Context**: Project started with DuckDB for JSON files, then needed Azure SQL for live Ipswich data, then PostgreSQL for analytics. Each has different SQL dialects and connection mechanics.

**Options considered**:
1. Hardcode a single database driver
2. Abstract base class with concrete adapters, selected by env var

**Choice**: Abstract base class `BaseDatabaseService` + `DB_MODE` env var

**Rationale**:
- Allows deploying the same codebase against different databases (local dev = DuckDB, production = Azure SQL)
- Azure SQL requires T-SQL syntax conversion (LIMIT → TOP, boolean literals); encapsulated in `AzureSQLDatabaseService._convert_sql_syntax()`
- SOCKS5 proxy requirement for Azure SQL (QuotaGuard static IP) is isolated to the Azure adapter

**Implications**:
- Adding a new database backend requires only implementing `BaseDatabaseService` interface
- LLM service and routes are completely database-agnostic

---

### Decision 3: Self-Hosted JWT Auth (Replacing Supabase)

**Context**: Originally used Supabase for auth and conversation storage. Supabase adds latency and cost; auth needs work with Heroku SOCKS proxy setup.

**Options considered**:
1. Keep Supabase
2. Self-hosted bcrypt + PyJWT + RDS PostgreSQL

**Choice**: Self-hosted JWT authentication on AWS RDS PostgreSQL

**Rationale**:
- Eliminates third-party dependency for auth; full control over token expiry and user schema
- RDS PostgreSQL already used for app data (conversations, learned queries); single connection pool
- bcrypt + PyJWT are mature, well-audited libraries

**Implications**:
- JWT tokens are stateless (no revocation without token blacklist); logout is client-side token deletion
- 1-week token expiry mitigates the lack of revocation

---

### Decision 4: SQL Learning Store with Usage-Ranked Examples

**Context**: Claude sometimes generates incorrect SQL for domain-specific databases (Ipswich fan data with prefixed column names). Providing relevant examples improves accuracy.

**Options considered**:
1. Static few-shot examples only
2. Static examples + user interaction history (learned queries ranked by usage)

**Choice**: Hybrid: static domain examples + RDS-persisted learned queries with keyword-weighted retrieval

**Rationale**:
- Static examples cover known domain patterns (ticket purchase, attendance, hospitality)
- Learned queries capture patterns Claude discovers that work for this specific database
- Usage count boosting ensures high-frequency patterns appear first in few-shot context
- Error patterns recorded separately; injected into system prompt as "avoid these" hints

**Implications**:
- `clear_learned_queries` admin endpoint allows cache invalidation when schema changes
- Memory-only fallback if RDS is unavailable

---

## Quality Attributes

### Modularity
**Rating**: high
**Evidence**: Database adapters implement a common ABC; LLM service is database-agnostic; auth and app-data services are optional (graceful degradation if RDS unavailable); frontend hooks are independent of components

### Testability
**Rating**: medium
**Evidence**: `pytest` with `FastAPI.TestClient` for route testing; database service interface enables mocking; LLM service not mocked in tests (requires API key)

### Performance
**Rating**: medium
**Expected**: Simple queries 100–500ms; complex Azure SQL queries 1–5s; LLM + extended thinking 5–10s total; SSE heartbeat prevents timeout up to ~10 minutes of query time

### Security
**Rating**: medium
**Measures**: JWT bearer auth with bcrypt passwords; SQL injection prevented by allowlist (SELECT/WITH only, dangerous keyword block); admin routes require `is_admin` claim in JWT; CORS configured (currently `*` for development)

### Scalability
**Rating**: low
**Current capacity**: Single Heroku Standard-2X dyno (1 worker); in-memory conversation store not shared across dynos
**Bottleneck**: Stateful in-memory conversation store; SSE streams tied to single process instance
