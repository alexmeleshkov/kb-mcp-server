# Database Abstraction

**uses**: [[duckdb]], [[postgresql]], [[azure-sql]], [[psycopg2]], [[fastapi]], [[pydantic]]

---

## Overview

Abstract base class pattern (`BaseDatabaseService` ABC) with three concrete implementations — DuckDB (local/S3), Azure SQL Server (via pytds + SOCKS5 proxy), and PostgreSQL (via psycopg2). The active implementation is selected at startup via `DB_MODE` config and injected into `app.state.db_service`. All LLM and API code programs against the shared interface.

**Key characteristics**:
- `BaseDatabaseService` ABC defines 7 abstract methods + 1 concrete `validate_query()`
- `DB_MODE` config selects implementation: `"duckdb"`, `"azure"`, `"postgres"`
- Instantiated once at startup in `main.py`, stored in `app.state.db_service`
- All three implementations expose identical `execute_query()`, `get_schema()`, `get_all_samples_for_prompt()` interfaces
- `db_type` abstract property returns DB identifier used for per-database learning store keying

---

## File Structure

```
backend/app/
  services/
    database_base.py    # BaseDatabaseService ABC — interface contract
    database.py         # DatabaseService (DuckDB) — local files + S3
    database_azure.py   # AzureDatabaseService — pytds + SOCKS5 proxy
    database_pg.py      # PostgresDatabaseService — psycopg2 pool
  main.py               # Startup: selects and initializes db_service
  core/
    config.py           # Settings: db_mode, azure_*/postgres_*/duckdb_* env vars
```

---

## Implementation Patterns

### 1. BaseDatabaseService ABC (database_base.py)

**Abstract interface**:
```python
class BaseDatabaseService(ABC):
    @abstractmethod def test_connection(self) -> bool: ...
    @abstractmethod def get_schema(self, refresh: bool = False) -> DatabaseSchema: ...
    @abstractmethod def execute_query(self, sql: str) -> QueryResult: ...
    @abstractmethod def get_loaded_tables(self) -> list[dict]: ...
    @abstractmethod def get_sample_data(self, table_name: str, limit: int = 5) -> QueryResult: ...
    @abstractmethod def get_all_samples_for_prompt(self, limit_per_table: int = 3) -> dict[str, list[dict]]: ...

    @property
    @abstractmethod
    def db_type(self) -> str: ...   # 'duckdb', 'mssql', 'postgres'

    def validate_query(self, sql: str) -> tuple[bool, Optional[str]]: ...  # concrete
```

### 2. Startup Selection (main.py)

```python
db_mode = settings.db_mode  # from DB_MODE env var

if db_mode == "azure":
    db_service = AzureDatabaseService(...)
elif db_mode == "postgres":
    db_service = PostgresDatabaseService(...)
else:  # default: duckdb
    db_service = DatabaseService()

app.state.db_service = db_service
```

### 3. DuckDB Implementation (database.py)

- Reads JSON files from local `UPLOAD_DIR` or S3 via boto3
- In-memory DuckDB connection, tables loaded as views
- Schema via `INFORMATION_SCHEMA.COLUMNS`
- `database_id` property returns `"duckdb"` (for learning store)
- `load_json_file()` / `load_from_s3()` methods (DuckDB-only additions)

### 4. Azure SQL Server Implementation (database_azure.py)

- Uses `pytds` with SOCKS5 proxy via `QuotaGuard` environment variables
- `_convert_to_mssql_syntax()` handles dialect differences: `LIMIT→TOP`, `ILIKE→LIKE`, boolean literals, `::` casts
- `database_id` returns `"azure_ipswich"` (hardcoded for Ipswich production DB)
- Schema via `sys.tables` + `sys.columns` + `sys.foreign_keys`

### 5. PostgreSQL Implementation (database_pg.py)

- Direct `psycopg2.connect()` (not pooled) with `autocommit=True`
- Query timeout: `SET statement_timeout = 30000` (30s) per query
- Schema via `information_schema.columns WHERE table_schema = 'public'`, row counts from `pg_class.reltuples` (approximate, instant)
- `db_type = 'postgres'`, `database_id = 'ipswich'` — hardcoded class attributes (not properties), identifies this as the Ipswich PostgreSQL database for `FewShotStore` example loading

**Note**: `PostgresDatabaseService` does NOT extend `BaseDatabaseService` — it was written separately as a near-copy of the Azure service. The `db_type` and `database_id` are class-level attributes rather than abstract property implementations.

---

## Configuration (environment variables)

- `DB_MODE` — `"duckdb"` (default) | `"azure"` | `"postgres"`
- `AZURE_SERVER`, `AZURE_DATABASE`, `AZURE_USERNAME`, `AZURE_PASSWORD` — Azure SQL
- `QUOTAGUARD_URL` — SOCKS5 proxy URL for Azure (Heroku add-on)
- `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DATABASE`, `POSTGRES_USER`, `POSTGRES_PASSWORD` — PostgreSQL

---

## ### db-chat-nl-master Implementation

- Production DB on Heroku: `azure` mode (Ipswich Town fan data on Azure SQL)
- PostgreSQL (`postgres` mode) used after migration from Azure SQL for Ipswich data
- DuckDB used for local development and uploaded JSON file exploration
- `db_service` injected via `request.app.state.db_service` in all route handlers (no dependency injection framework — direct attribute access)
- `database_id` property critical for per-database learning store scoping — each DB accumulates its own NL→SQL history
