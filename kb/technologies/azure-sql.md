# Azure SQL

**Category**: Database / Cloud Managed Service
**Website**: https://azure.microsoft.com/en-us/products/azure-sql
**Documentation**: https://learn.microsoft.com/en-us/azure/azure-sql

---

## Overview

Microsoft Azure SQL Server used in this project as the production database holding live Ipswich Town fan data. Connected via the `pytds` pure-Python driver over a SOCKS5 proxy (QuotaGuard) because the Heroku dyno cannot connect to Azure SQL directly.

---

## db-chat-nl-master Implementation

**Role**: Production database for Ipswich Town fan data — activated when `DB_MODE=azure`.

**File**: `backend/app/services/database_azure.py` — `AzureSQLDatabaseService` (implements `BaseDatabaseService`)

**Connection setup**: `pytds.connect()` with optional SOCKS5 socket injected via `QUOTAGUARDSTATIC_URL`. Port 1433. Connection timeout 30s. Query lock timeout 60s (`SET LOCK_TIMEOUT 60000`).

**Authentication**: `AZURE_SQL_SERVER`, `AZURE_SQL_DATABASE`, `AZURE_SQL_USER`, `AZURE_SQL_PASSWORD` environment variables read via `Settings` (pydantic-settings).

**Reconnection**: `_ensure_connection()` called before every schema fetch and query execution — sends `SELECT 1` and reinitializes on failure (connection drops silently on Heroku).

**Schema introspection**: Uses `INFORMATION_SCHEMA.COLUMNS` for column listing, `sys.partitions` (indexed join on `index_id IN (0, 1)`) for approximate row counts — faster than `COUNT(*)` for large tables.

**Column naming quirk**: Ipswich database columns are prefixed with table name (e.g., `access.fan_id`). `AzureSQLDatabaseService.get_schema()` preserves these as-is. `SchemaAnalyzer` in `query_intelligence.py` detects the pattern and injects the hint "ALWAYS use [brackets] around column names" into the LLM system prompt.

**Dialect conversion** (`_convert_sql_syntax()`):
- `LIMIT N` → `SELECT TOP N` (handles `SELECT DISTINCT TOP N` correctly)
- `ILIKE` → `LIKE` (Azure SQL is case-insensitive by default)
- `true`/`false` → `1`/`0`
- `::type` casts → not converted (Claude avoids PostgreSQL-specific casts when schema hints T-SQL)

**Row limit**: Auto-appended as `LIMIT {max_query_results}` if not present, then converted to `TOP N` by `_convert_sql_syntax()`. Default `max_query_results = 1000`.

**Error handling**: `pytds.OperationalError` with "timeout" or "lock" in message → user-friendly "try a more specific query" response instead of raw DB error. Other SQL errors passed to Claude as `tool_result` with `success=false` so Claude can self-correct.

**database_id**: Returns `"azure_{settings.azure_sql_database}"` (e.g., `"azure_ipswich"`) — used by `FewShotStore` to scope NL→SQL learned examples per database.

**Production deployment**: Heroku Standard-2X dyno. `QUOTAGUARDSTATIC_URL` Heroku add-on provides a static IP allowlisted on Azure SQL firewall. SOCKS5 port 1080 used (not HTTP port 9293) because raw TCP is needed for SQL Server TDS protocol.

---

## Configuration

| Variable | Description |
|---|---|
| `DB_MODE` | Set to `"azure"` to activate this implementation |
| `AZURE_SQL_SERVER` | Azure SQL hostname |
| `AZURE_SQL_DATABASE` | Database name (also used as `database_id` suffix) |
| `AZURE_SQL_USER` | SQL auth username |
| `AZURE_SQL_PASSWORD` | SQL auth password |
| `QUOTAGUARDSTATIC_URL` | SOCKS5 proxy URL (`http://user:pass@host:port`) |

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Technologies often used with**: [[duckdb]], [[postgresql]], [[fastapi]], [[database-abstraction]]
**Features**: [[schema-introspection]], [[query-validation]], [[natural-language-sql]]
