# psycopg2

**Category**: Database Driver / Library
**Website**: https://www.psycopg.org
**Documentation**: https://www.psycopg.org/docs

---

## Overview

psycopg2 is the PostgreSQL driver used for all PostgreSQL connections in this project. It serves two distinct roles: application data access (users, conversations, messages, learned queries via connection pool) and business data querying when `DB_MODE=postgres`.

---

## db-chat-nl-master Implementation

**Role**: PostgreSQL connectivity — both the app data RDS pool and the optional business-data query backend.

**Files**:
- `backend/app/services/app_data.py` — `AppDataService`: pool-based CRUD for app tables
- `backend/app/services/auth.py` — `AuthService`: pool-based user auth queries
- `backend/app/services/database_pg.py` — `PostgresDatabaseService`: direct connection for business data
- `backend/app/main.py` — pool creation at startup

**Connection Pool** (app data, in `main.py`):
```python
pool.ThreadedConnectionPool(minconn=1, maxconn=5, host=..., port=5432, ...)
```
Both `AppDataService` and `AuthService` receive this pool. Services call `pool.getconn()` to acquire a connection and `pool.putconn(conn)` in `finally` blocks. `pool.closeall()` is called on app shutdown.

**Raw SQL Pattern** (no ORM): All queries use parameterized `%s` placeholders. Examples from `app_data.py`:
- Insert with RETURNING: `INSERT INTO conversations (user_id, title) VALUES (%s, %s) RETURNING id, ...`
- Join with subquery: `SELECT c.id, ..., (SELECT COUNT(*) FROM messages WHERE conversation_id = c.id) FROM conversations c JOIN app_users u ON c.user_id = u.id`

**Business Data Mode** (`database_pg.py`):
- Direct connection (not pooled): `psycopg2.connect(host=..., connect_timeout=30)`
- `autocommit = True` — no explicit transaction management needed for read-only queries
- `from psycopg2.extras import RealDictCursor` — imported but standard cursor used for list-based row access
- Query timeout via `SET statement_timeout = 30000` (30s per query)
- Reconnect: `_ensure_connection()` pings with `SELECT 1`, calls `_init_database()` on failure

**Schema Introspection** (`database_pg.py`):
- `information_schema.tables` for table list (public schema, BASE TABLE only)
- `pg_class.reltuples::bigint` for fast approximate row counts (avoids slow `COUNT(*)`)
- `information_schema.columns` for column metadata (ordered by `ordinal_position`)

**psycopg2 Version Notes**: The project uses the sync psycopg2 (not psycopg3 / asyncpg) — consistent with FastAPI's sync route handlers for database operations. `psycopg2-binary` likely used (not compiled from source) given the Heroku deployment.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[authentication]], [[conversation-crud]], [[learning-store]], [[schema-introspection]]
**Technologies often used with**: [[postgresql]], [[fastapi]], [[jwt]], [[bcrypt]]
