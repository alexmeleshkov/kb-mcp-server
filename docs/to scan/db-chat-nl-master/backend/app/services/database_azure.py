"""
Azure SQL Server database service.
For use with live Ipswich Town database.
Uses pytds (pure Python) to support SOCKS proxy.
"""

import os
import re
import time
from typing import Optional
from urllib.parse import urlparse

# Note: SOCKS proxy is configured per-connection, not globally
# This avoids breaking Supabase and other HTTP connections

import pytds

from ..core.config import get_settings
from ..core.logging import get_logger
from ..models.database import ColumnInfo, DatabaseSchema, TableInfo
from ..schemas.chat import QueryResult
from .database_base import BaseDatabaseService

logger = get_logger(__name__)

# Query timeout in seconds (60s for Azure - it's slower than RDS)
QUERY_TIMEOUT_SEC = 60


class DatabaseError(Exception):
    """Custom exception for database operations."""
    pass


class QueryTimeoutError(DatabaseError):
    """Raised when a query exceeds the timeout limit."""
    pass


class AzureSQLDatabaseService(BaseDatabaseService):
    """
    Service for querying Azure SQL Server databases.
    """

    def __init__(self) -> None:
        """Initialize the database service."""
        self._settings = get_settings()
        self._conn = None
        self._schema_cache: Optional[DatabaseSchema] = None
        self._loaded_tables: dict = {}
        self._init_database()

    def _get_proxy_socket(self, server: str, port: int):
        """Create a SOCKS5 proxy socket for Azure SQL connection."""
        import socks
        import socket

        # Get QuotaGuard SOCKS proxy URL from environment
        proxy_url = os.environ.get('QUOTAGUARDSTATIC_URL')
        if not proxy_url:
            logger.info("No QUOTAGUARDSTATIC_URL - connecting directly")
            return None

        try:
            # Parse proxy URL: http://user:pass@host:port
            parsed = urlparse(proxy_url)
            proxy_host = parsed.hostname
            # QuotaGuard SOCKS5 is on port 1080, HTTP is on 9293
            # We need SOCKS5 for raw TCP (SQL Server)
            proxy_port = 1080
            proxy_user = parsed.username
            proxy_pass = parsed.password

            logger.info(f"Using SOCKS5 proxy: {proxy_host}:{proxy_port}")

            # Create SOCKS5 socket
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

            return sock

        except Exception as e:
            logger.error(f"Failed to create proxy socket: {e}")
            return None

    def _init_database(self) -> None:
        """Initialize Azure SQL connection using pytds (pure Python)."""
        import ssl
        import certifi

        try:
            server = self._settings.azure_sql_server
            port = 1433

            # Try to create proxy socket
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
                connect_kwargs['sock'] = proxy_sock
                logger.info(f"Connecting to Azure SQL via SOCKS proxy...")
            else:
                logger.info(f"Connecting to Azure SQL directly...")

            self._conn = pytds.connect(**connect_kwargs)
            logger.info(f"Azure SQL connected to {server}")

            # Pre-populate _loaded_tables
            self._refresh_loaded_tables()

        except Exception as e:
            logger.error(f"Failed to connect to Azure SQL: {e}")
            raise DatabaseError(f"Failed to connect to Azure SQL: {str(e)}") from e

    def _refresh_loaded_tables(self) -> None:
        """Refresh the list of loaded tables."""
        if not self._conn:
            return
        try:
            cursor = self._conn.cursor()
            cursor.execute("""
                SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES
                WHERE TABLE_TYPE = 'BASE TABLE'
            """)
            for (table_name,) in cursor.fetchall():
                self._loaded_tables[table_name] = {"filename": f"{table_name} (Azure Live)"}
        except Exception as e:
            logger.warning(f"Could not refresh loaded tables: {e}")

    def _ensure_connection(self) -> None:
        """Ensure database connection is alive, reconnect if needed."""
        try:
            if self._conn:
                cursor = self._conn.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            logger.warning("Connection lost, reconnecting...")
            self._init_database()

    @property
    def db_type(self) -> str:
        return "azure"

    @property
    def database_id(self) -> str:
        """Return unique database identifier."""
        return f"azure_{self._settings.azure_sql_database}"

    def test_connection(self) -> bool:
        """Test database connectivity."""
        try:
            if self._conn:
                cursor = self._conn.cursor()
                cursor.execute("SELECT 1")
                return True
            return False
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False

    def get_schema(self, refresh: bool = False) -> DatabaseSchema:
        """Retrieve database schema information."""
        if self._schema_cache is not None and not refresh:
            return self._schema_cache

        # Ensure connection is alive before fetching schema
        self._ensure_connection()

        logger.info("Fetching database schema from Azure SQL...")
        schema = DatabaseSchema(database_name=self._settings.azure_sql_database)

        if not self._conn:
            return schema

        try:
            cursor = self._conn.cursor()

            # Get all tables
            cursor.execute("""
                SELECT TABLE_NAME
                FROM INFORMATION_SCHEMA.TABLES
                WHERE TABLE_TYPE = 'BASE TABLE'
            """)
            tables = cursor.fetchall()

            # Get approximate row counts from sys.partitions (faster than COUNT(*))
            cursor.execute("""
                SELECT t.name, SUM(p.rows)
                FROM sys.tables t
                INNER JOIN sys.partitions p ON t.object_id = p.object_id
                WHERE p.index_id IN (0, 1)
                GROUP BY t.name
            """)
            row_counts = {name: int(count) for name, count in cursor.fetchall()}

            for (table_name,) in tables:
                # Get columns
                cursor.execute("""
                    SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_NAME = %s
                    ORDER BY ORDINAL_POSITION
                """, (table_name,))
                columns = cursor.fetchall()

                column_list = []
                for col_name, col_type, nullable in columns:
                    # Keep full column name with table prefix (e.g., "access.fan_id")
                    # This database uses prefixed column names as actual column names
                    column_list.append(ColumnInfo(
                        name=col_name,
                        data_type=col_type,
                        is_nullable=nullable == 'YES',
                        is_primary_key=col_name.lower().endswith('.id'),
                    ))

                schema.tables.append(TableInfo(
                    name=table_name,
                    schema_name='dbo',
                    columns=column_list,
                    row_count=row_counts.get(table_name, 0),
                    description=f"Table {table_name}"
                ))

        except Exception as e:
            logger.error(f"Failed to get schema: {e}")
            # Don't cache empty schema - try again next time
            return schema

        # Only cache if we got tables
        if schema.tables:
            self._schema_cache = schema
        logger.info(f"Schema loaded: {len(schema.tables)} tables")
        return schema

    def _convert_sql_syntax(self, sql: str) -> str:
        """
        Convert PostgreSQL/standard SQL syntax to SQL Server syntax.
        """
        # Convert LIMIT to TOP
        limit_match = re.search(r'\bLIMIT\s+(\d+)\s*$', sql, re.IGNORECASE)
        if limit_match:
            limit_value = limit_match.group(1)
            sql = re.sub(r'\bLIMIT\s+\d+\s*$', '', sql, flags=re.IGNORECASE)
            # Handle SELECT DISTINCT - TOP goes after DISTINCT in T-SQL
            if re.match(r'^SELECT\s+DISTINCT\s+', sql, re.IGNORECASE):
                sql = re.sub(r'^SELECT\s+DISTINCT\s+', f'SELECT DISTINCT TOP {limit_value} ', sql, flags=re.IGNORECASE)
            else:
                sql = re.sub(r'^SELECT\s+', f'SELECT TOP {limit_value} ', sql, flags=re.IGNORECASE)

        # Convert ILIKE to LIKE (SQL Server is case-insensitive by default)
        sql = re.sub(r'\bILIKE\b', 'LIKE', sql, flags=re.IGNORECASE)

        # Convert boolean literals
        sql = re.sub(r'\btrue\b', '1', sql, flags=re.IGNORECASE)
        sql = re.sub(r'\bfalse\b', '0', sql, flags=re.IGNORECASE)

        return sql

    def execute_query(self, sql: str) -> QueryResult:
        """Execute a SQL query and return results."""
        # Validate query
        is_valid, error_msg = self.validate_query(sql)
        if not is_valid:
            return QueryResult(
                columns=[],
                rows=[],
                row_count=0,
                execution_time_ms=0,
                error=error_msg
            )

        # Ensure connection is alive
        self._ensure_connection()

        if not self._conn:
            return QueryResult(
                columns=[],
                rows=[],
                row_count=0,
                execution_time_ms=0,
                error="Database connection not available"
            )

        start_time = time.time()

        try:
            # Apply row limit if not present
            limited_sql = self._apply_row_limit(sql)

            # Convert SQL syntax for SQL Server
            converted_sql = self._convert_sql_syntax(limited_sql)

            cursor = self._conn.cursor()
            # Set query timeout (in seconds for pytds)
            cursor.execute(f"SET LOCK_TIMEOUT {QUERY_TIMEOUT_SEC * 1000}")
            cursor.execute(converted_sql)

            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            row_data = [list(row) for row in rows]

            execution_time = (time.time() - start_time) * 1000
            max_results = self._settings.max_query_results
            truncated = len(row_data) >= max_results

            logger.info(f"Query executed: {len(row_data)} rows in {execution_time:.2f}ms")

            return QueryResult(
                columns=columns,
                rows=row_data,
                row_count=len(row_data),
                execution_time_ms=round(execution_time, 2),
                truncated=truncated
            )

        except pytds.OperationalError as e:
            execution_time = (time.time() - start_time) * 1000
            error_str = str(e)
            if "timeout" in error_str.lower() or "lock" in error_str.lower():
                logger.warning(f"Query timed out after {execution_time:.0f}ms")
                return QueryResult(
                    columns=[],
                    rows=[],
                    row_count=0,
                    execution_time_ms=round(execution_time, 2),
                    error="This question requires analyzing a lot of data. Could you try asking about a specific time period, category, or limit the results? For example: 'Show top 10...' or 'How many... in 2024?'"
                )
            # Return SQL syntax errors to Claude so it can fix them
            logger.warning(f"SQL error: {error_str}")
            return QueryResult(
                columns=[],
                rows=[],
                row_count=0,
                execution_time_ms=round(execution_time, 2),
                error=f"SQL error: {error_str}"
            )

        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            error_msg = str(e)
            logger.error(f"Query execution error: {error_msg}")

            return QueryResult(
                columns=[],
                rows=[],
                row_count=0,
                execution_time_ms=round(execution_time, 2),
                error=f"Query execution failed: {error_msg}"
            )

    def _apply_row_limit(self, sql: str) -> str:
        """Apply row limit to query if not already present."""
        sql_normalized = re.sub(r'\s+', ' ', sql.strip()).upper()
        max_results = self._settings.max_query_results

        # Check if LIMIT or TOP already present
        if re.search(r'\bLIMIT\s+\d+', sql_normalized, re.IGNORECASE):
            return sql
        if re.search(r'\bTOP\s+\d+', sql_normalized, re.IGNORECASE):
            return sql

        return f"{sql.rstrip().rstrip(';')} LIMIT {max_results}"

    def get_loaded_tables(self) -> list[dict]:
        """Get list of all tables."""
        schema = self.get_schema()
        return [
            {
                "name": table.name,
                "filename": f"{table.name} (Azure Live)",
                "row_count": table.row_count
            }
            for table in schema.tables
        ]

    def get_sample_data(self, table_name: str, limit: int = 5) -> QueryResult:
        """Get sample data from a table."""
        sql = f"SELECT TOP {limit} * FROM [{table_name}]"
        return self.execute_query(sql)

    def get_all_samples_for_prompt(self, limit_per_table: int = 3) -> dict[str, list[dict]]:
        """Get sample rows from all tables for LLM context."""
        samples = {}
        schema = self.get_schema()

        for table in schema.tables:
            try:
                result = self.get_sample_data(table.name, limit_per_table)
                if result.rows and result.columns:
                    samples[table.name] = [
                        dict(zip(result.columns, row))
                        for row in result.rows
                    ]
            except Exception as e:
                logger.warning(f"Could not get samples for {table.name}: {e}")

        return samples
