# PostgreSQL

**Category**: Database
**Website**: https://www.postgresql.org
**Documentation**: https://www.postgresql.org/docs

---

## Overview

PostgreSQL is used for two distinct purposes in this project: as the application data store (users, conversations, messages, learned queries) running on AWS RDS, and optionally as one of three queryable business-data backends selectable via `DB_MODE=postgres`.

---

## db-chat-nl-master Implementation

**Role (dual)**: Application data store (RDS, always active when `POSTGRES_HOST` set) + optional business data query target (`DB_MODE=postgres`).

**Files**:
- `backend/app/services/app_data.py` — `AppDataService`: all CRUD for `conversations`, `messages`, `learned_queries`, `app_users` tables
- `backend/app/services/database_pg.py` — `PostgresDatabaseService`: business data query backend (when `DB_MODE=postgres`)
- `backend/app/services/auth.py` — `AuthService`: reads/writes `app_users` table
- `backend/app/main.py` — connection pool initialization at startup

**App Data Schema** (RDS tables, from `rds_schema.sql`):
- `app_users (id UUID PK, email, password_hash, is_admin BOOL, created_at, last_login_at)`
- `conversations (id UUID PK, user_id FK→app_users, title, created_at, updated_at)`
- `messages (id UUID PK, conversation_id FK→conversations CASCADE DELETE, role, content, metadata JSONB, created_at)`
- `learned_queries (id UUID PK, database_id, database_type, question, sql_query, success BOOL, execution_time_ms, row_count, error_pattern, usage_count, last_used_at)`

**Connection Pool** (created in `main.py` lifespan):
```python
pool.ThreadedConnectionPool(minconn=1, maxconn=5, host=..., port=5432, ...)
```
Pool is shared between `AppDataService` and `AuthService` via `getconn()`/`putconn()` calls. Pool is closed on shutdown via `closeall()`.

**Business Data Mode** (`PostgresDatabaseService` in `database_pg.py`):
- `database_id = 'ipswich'` (hardcoded — identifies this as the Ipswich fan dataset)
- Schema introspection: `information_schema.tables` + `pg_class.reltuples` for fast approximate row counts
- Query timeout: `SET statement_timeout = 30000` (30s) before each query via `psycopg2.errors.QueryCanceled`
- SELECT-only enforcement: same keyword blocklist as DuckDB service

**Query Limits**:
- `max_query_results = 1000` (env: `MAX_QUERY_RESULTS`) — applied via `LIMIT` injection if not already present

**Learned Queries Cleanup**: `AppDataService._cleanup_learned_queries` deletes excess records over 100 per `database_id`, ordered by `usage_count ASC, last_used_at ASC`.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[authentication]], [[conversation-crud]], [[learning-store]], [[schema-introspection]]
**Technologies often used with**: [[psycopg2]], [[fastapi]], [[jwt]], [[bcrypt]]
