# pytds

**Category**: Database Driver / Library
**Website**: https://pypi.org/project/python-tds
**Documentation**: https://python-tds.readthedocs.io

---

## Overview

pytds is a pure-Python TDS (Tabular Data Stream) driver for SQL Server. It is used in this project specifically because it supports injecting a custom socket, enabling SOCKS5 proxy connections to Azure SQL Server through the QuotaGuard static IP service on Heroku.

---

## db-chat-nl-master Implementation

**Role**: Connect to Azure SQL Server (Ipswich Town live database) through a SOCKS5 proxy.

**Files**:
- `backend/app/services/database_azure.py` — `AzureSQLDatabaseService`: all Azure SQL operations
- `backend/app/core/config.py` — `azure_sql_server`, `azure_sql_database`, `azure_sql_user`, `azure_sql_password` settings

**Why pytds over pyodbc**: pytds accepts a pre-connected `sock` parameter, allowing a SOCKS5 proxy socket to be injected. pyodbc/ODBC drivers use their own internal socket management and cannot be proxied this way.

**SOCKS5 Proxy Flow** (`_get_proxy_socket` in `database_azure.py`):
1. Reads `QUOTAGUARDSTATIC_URL` env var (format: `http://user:pass@host:port`)
2. Creates `socks.socksocket(AF_INET, SOCK_STREAM)` via PySocks library
3. Configures SOCKS5: proxy on port `1080` (not HTTP port 9293 — raw TCP needs SOCKS5)
4. `sock.settimeout(30)`, then `sock.connect((azure_sql_server, 1433))`
5. Passes socket to `pytds.connect(sock=proxy_sock, ...)`
6. Falls back to direct connection if `QUOTAGUARDSTATIC_URL` not set

**Connection Parameters** (`pytds.connect()`):
- `server`, `user`, `password`, `database` from `Settings`
- `timeout=30`, `port=1433`
- `cafile=certifi.where()`, `validate_host=False` — uses certifi for SSL but skips hostname verification

**SQL Dialect Conversion** (`_convert_sql_syntax` in `database_azure.py`):
The LLM generates standard SQL but Azure SQL Server uses T-SQL. The service converts:
- `LIMIT N` → `SELECT TOP N ...` (regex: strips trailing `LIMIT N`, inserts `TOP N` after `SELECT [DISTINCT]`)
- `ILIKE` → `LIKE` (SQL Server collation is case-insensitive by default)
- `true`/`false` → `1`/`0` (T-SQL boolean literals)

**Query Timeout**: `SET LOCK_TIMEOUT {60 * 1000}` (60 seconds in ms for T-SQL) sent before each query.

**Reconnect**: `_ensure_connection()` sends `SELECT 1` before each query; if it fails, calls `_init_database()` to reconnect.

**Schema Discovery**: `INFORMATION_SCHEMA.TABLES` + `INFORMATION_SCHEMA.COLUMNS` for column metadata; `sys.partitions` for fast approximate row counts (avoids `COUNT(*)` on large tables).

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[database-abstraction]], [[schema-introspection]], [[query-validation]]
**Technologies often used with**: [[fastapi]], [[anthropic-claude]], [[duckdb]], [[psycopg2]]
