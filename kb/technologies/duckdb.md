# DuckDB

**Category**: Database / Analytics Engine
**Website**: https://duckdb.org
**Documentation**: https://duckdb.org/docs

---

## Overview

DuckDB is the default database mode (`DB_MODE=duckdb`) in this project, used to query JSON and Parquet files loaded from S3 or uploaded directly. It runs embedded in the FastAPI process — no separate server required.

---

## db-chat-nl-master Implementation

**Role**: Default query engine for JSON/Parquet data; selected when `DB_MODE` is unset or `"duckdb"`.

**Files**:
- `backend/app/services/database.py` — `DatabaseService`: DuckDB connection, S3 integration, file loading, query execution
- `backend/app/main.py` — instantiates `DatabaseService()` when `db_mode != "azure"` and `db_mode != "postgres"`
- `convert_json_to_parquet.py`, `convert_to_parquet.py` — utilities for converting source data to Parquet format

**Two Connection Modes**:
- File-based: `duckdb.connect("uploads/data.duckdb")` — persists loaded tables across restarts; used in local development
- In-memory: `duckdb.connect(":memory:")` — enabled via `DUCKDB_IN_MEMORY=true`; required on Heroku to avoid file lock issues with ephemeral filesystem

**S3 Integration**:
- Credentials configured via `CREATE SECRET IF NOT EXISTS s3_secret (TYPE S3, KEY_ID ..., SECRET ..., REGION ...)` at startup
- S3 files registered as views: `CREATE OR REPLACE VIEW {table_name} AS SELECT * FROM read_parquet('{s3_path}')` (Parquet preferred over JSON for query performance)
- JSON fallback: `read_json_auto('{s3_path}', ignore_errors=true)`
- Column prefixes stripped: columns like `"communication.source"` are aliased to `"source"` via `ALTER TABLE RENAME COLUMN`

**File Upload Flow**:
1. JSON uploaded via `POST /api/v1/database/upload`
2. Control chars stripped by `_sanitize_json_file()` (removes `\x00-\x08\x0b\x0c\x0e-\x1f`)
3. `CREATE TABLE {name} AS SELECT * FROM read_json_auto('{path}', ignore_errors=true)`
4. Schema cache invalidated

**Query Execution**:
- SELECT-only enforcement via keyword blocklist: INSERT, UPDATE, DELETE, DROP, TRUNCATE, ALTER, CREATE, EXEC, EXECUTE, GRANT, REVOKE
- Row limit auto-appended: `LIMIT {max_query_results}` (default 1000) if not already in query
- Results serialized: `datetime` → ISO string, `Decimal` → float, `bytes` → UTF-8 string

**Schema Discovery**: Reads `DESCRIBE {table_name}` for column types; row count stored in `_loaded_tables` dict in-memory.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[database-abstraction]], [[schema-introspection]], [[query-validation]], [[natural-language-sql]]
**Technologies often used with**: [[fastapi]], [[anthropic-claude]], [[psycopg2]]
