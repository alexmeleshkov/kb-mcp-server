# Azure SQL Server via pytds with SOCKS5 Proxy and SQL Dialect Conversion

**Language**: python
**Technology**: azure-sql
**Feature**: database-abstraction
**Source project**: db-chat-nl-master
**Key files**: backend/app/services/database_azure.py

---

## Overview

Demonstrates connecting to an Azure SQL Server database through a SOCKS5 proxy using
`pytds` (pure-Python TDS driver). The proxy is injected at the socket level so the
rest of the application makes no changes. Also shows automatic SQL dialect conversion
(`LIMIT` → `TOP`, `ILIKE` → `LIKE`, boolean literals `true/false` → `1/0`) so that
LLM-generated PostgreSQL-flavored SQL works transparently against SQL Server.

This pattern is necessary when Azure SQL Server is behind a static IP firewall and your
deployment platform (e.g., Heroku) does not have a fixed outbound IP. QuotaGuard Static
provides a SOCKS5 proxy with a fixed IP that can be whitelisted.

## Code

```python
# backend/app/services/database_azure.py

import os
import re
import time
from typing import Optional
from urllib.parse import urlparse

import pytds

from ..core.config import get_settings
from ..core.logging import get_logger
from .database_base import BaseDatabaseService

logger = get_logger(__name__)

QUERY_TIMEOUT_SEC = 60  # Azure is slower than RDS


class AzureSQLDatabaseService(BaseDatabaseService):

    def __init__(self) -> None:
        self._settings = get_settings()
        self._conn = None
        self._schema_cache = None
        self._loaded_tables: dict = {}
        self._init_database()

    # ------------------------------------------------------------------
    # SOCKS5 proxy socket injection
    # ------------------------------------------------------------------

    def _get_proxy_socket(self, server: str, port: int):
        """
        Create a connected SOCKS5 socket for pytds to reuse.
        Returns None when no proxy is configured (direct connect).
        """
        import socks
        import socket

        proxy_url = os.environ.get('QUOTAGUARDSTATIC_URL')
        if not proxy_url:
            logger.info("No QUOTAGUARDSTATIC_URL - connecting directly")
            return None

        try:
            parsed = urlparse(proxy_url)
            proxy_host = parsed.hostname
            # QuotaGuard SOCKS5 is on port 1080 (HTTP on 9293)
            proxy_port = 1080
            proxy_user = parsed.username
            proxy_pass = parsed.password

            sock = socks.socksocket(socket.AF_INET, socket.SOCK_STREAM)
            sock.set_proxy(
                proxy_type=socks.SOCKS5,
                addr=proxy_host,
                port=proxy_port,
                username=proxy_user,
                password=proxy_pass
            )
            sock.settimeout(30)
            sock.connect((server, port))
            logger.info(f"Using SOCKS5 proxy: {proxy_host}:{proxy_port}")
            return sock

        except Exception as e:
            logger.error(f"Failed to create proxy socket: {e}")
            return None

    # ------------------------------------------------------------------
    # Connection init
    # ------------------------------------------------------------------

    def _init_database(self) -> None:
        import certifi

        server = self._settings.azure_sql_server
        port = 1433

        proxy_sock = self._get_proxy_socket(server, port)

        connect_kwargs = {
            'server': server,
            'user': self._settings.azure_sql_user,
            'password': self._settings.azure_sql_password,
            'database': self._settings.azure_sql_database,
            'timeout': 30,
            'port': port,
            'cafile': certifi.where(),
            'validate_host': False,
        }

        if proxy_sock:
            # pytds accepts a pre-connected socket via the 'sock' keyword
            connect_kwargs['sock'] = proxy_sock

        self._conn = pytds.connect(**connect_kwargs)
        self._refresh_loaded_tables()

    def _ensure_connection(self) -> None:
        """Ping the connection; reconnect if dead."""
        try:
            if self._conn:
                self._conn.cursor().execute("SELECT 1")
        except Exception:
            logger.warning("Connection lost, reconnecting...")
            self._init_database()

    # ------------------------------------------------------------------
    # SQL dialect conversion  (PostgreSQL → T-SQL)
    # ------------------------------------------------------------------

    def _convert_sql_syntax(self, sql: str) -> str:
        """
        Convert PostgreSQL/standard SQL syntax to SQL Server T-SQL syntax.
        Called automatically before every execute_query().
        """
        # LIMIT N  →  SELECT TOP N  (handles DISTINCT correctly)
        limit_match = re.search(r'\bLIMIT\s+(\d+)\s*$', sql, re.IGNORECASE)
        if limit_match:
            limit_value = limit_match.group(1)
            sql = re.sub(r'\bLIMIT\s+\d+\s*$', '', sql, flags=re.IGNORECASE)
            if re.match(r'^SELECT\s+DISTINCT\s+', sql, re.IGNORECASE):
                sql = re.sub(
                    r'^SELECT\s+DISTINCT\s+',
                    f'SELECT DISTINCT TOP {limit_value} ',
                    sql, flags=re.IGNORECASE
                )
            else:
                sql = re.sub(
                    r'^SELECT\s+', f'SELECT TOP {limit_value} ', sql, flags=re.IGNORECASE
                )

        # ILIKE  →  LIKE  (SQL Server is case-insensitive by collation default)
        sql = re.sub(r'\bILIKE\b', 'LIKE', sql, flags=re.IGNORECASE)

        # true / false  →  1 / 0
        sql = re.sub(r'\btrue\b', '1', sql, flags=re.IGNORECASE)
        sql = re.sub(r'\bfalse\b', '0', sql, flags=re.IGNORECASE)

        return sql

    def _apply_row_limit(self, sql: str) -> str:
        """Append a LIMIT if neither LIMIT nor TOP is already present."""
        sql_norm = re.sub(r'\s+', ' ', sql.strip()).upper()
        max_results = self._settings.max_query_results

        if re.search(r'\bLIMIT\s+\d+', sql_norm) or re.search(r'\bTOP\s+\d+', sql_norm):
            return sql
        return f"{sql.rstrip().rstrip(';')} LIMIT {max_results}"

    # ------------------------------------------------------------------
    # Query execution
    # ------------------------------------------------------------------

    def execute_query(self, sql: str) -> QueryResult:
        is_valid, error_msg = self.validate_query(sql)
        if not is_valid:
            return QueryResult(columns=[], rows=[], row_count=0,
                               execution_time_ms=0, error=error_msg)

        self._ensure_connection()
        start_time = time.time()

        try:
            limited_sql = self._apply_row_limit(sql)
            converted_sql = self._convert_sql_syntax(limited_sql)

            cursor = self._conn.cursor()
            cursor.execute(f"SET LOCK_TIMEOUT {QUERY_TIMEOUT_SEC * 1000}")
            cursor.execute(converted_sql)

            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            rows = [list(row) for row in cursor.fetchall()]
            execution_time = (time.time() - start_time) * 1000

            return QueryResult(
                columns=columns,
                rows=rows,
                row_count=len(rows),
                execution_time_ms=round(execution_time, 2),
                truncated=len(rows) >= self._settings.max_query_results
            )

        except pytds.OperationalError as e:
            error_str = str(e)
            if "timeout" in error_str.lower() or "lock" in error_str.lower():
                return QueryResult(
                    columns=[], rows=[], row_count=0,
                    execution_time_ms=round((time.time() - start_time) * 1000, 2),
                    error="This question requires analyzing a lot of data. "
                          "Try asking about a specific time period or limit the results."
                )
            return QueryResult(
                columns=[], rows=[], row_count=0,
                execution_time_ms=round((time.time() - start_time) * 1000, 2),
                error=f"SQL error: {error_str}"
            )
```

## How It Works

1. **SOCKS5 socket injection**: `socks.socksocket` from the `PySocks` library creates a
   TCP socket that tunnels through a SOCKS5 proxy. `sock.connect()` is called before
   passing the socket to `pytds.connect()` via the `sock=` keyword. pytds treats it as
   a regular TCP socket and proceeds with TDS handshake over the tunnel.

2. **Conditional proxy**: When `QUOTAGUARDSTATIC_URL` is absent (local development),
   `_get_proxy_socket()` returns `None` and pytds connects directly. No code path
   changes between environments.

3. **`LIMIT → TOP` conversion**: SQL Server does not support `LIMIT`. The regex strips
   trailing `LIMIT N` and injects `TOP N` right after `SELECT` (or `SELECT DISTINCT`).
   Only trailing `LIMIT` is matched to avoid false positives inside subqueries.

4. **`ILIKE → LIKE`**: Azure SQL Server collations are typically case-insensitive by
   default, so `LIKE` behaves the same as PostgreSQL's `ILIKE`. Simple word-boundary
   substitution is safe here.

5. **Boolean literal normalization**: SQL Server has no `true`/`false` literals; they
   must be `1`/`0`. Word-boundary regex avoids collateral replacement inside column
   names like `is_active` or `truncated`.

6. **Timeout handling**: `SET LOCK_TIMEOUT` is executed before the query to limit how
   long a row lock can block. Timeout errors are caught and returned as user-friendly
   messages rather than raw exceptions — the LLM sees these and can rephrase the query.

## Usage

```python
# In main.py — select database implementation via DB_MODE env var:
from app.services.database_azure import AzureSQLDatabaseService
from app.services.database import DuckDBDatabaseService
from app.services.database_pg import PostgreSQLDatabaseService

DB_MODE = os.getenv("DB_MODE", "duckdb")

if DB_MODE == "azure":
    db_service = AzureSQLDatabaseService()
elif DB_MODE == "postgres":
    db_service = PostgreSQLDatabaseService()
else:
    db_service = DuckDBDatabaseService()

app.state.db_service = db_service
```

## Related

- Technology: [[azure-sql]]
- Technology: [[duckdb]]
- Technology: [[postgresql]]
- Feature: [[database-abstraction]]
- Feature: [[query-validation]]
- Project: [[db-chat-nl-master]]
