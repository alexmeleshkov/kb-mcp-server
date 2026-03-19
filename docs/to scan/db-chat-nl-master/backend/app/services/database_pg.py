"""
PostgreSQL database service.
For use with AWS RDS or other PostgreSQL databases.
"""

import re
import time
from typing import Optional

import psycopg2
import psycopg2.errors
from psycopg2.extras import RealDictCursor

from ..core.config import get_settings
from ..core.logging import get_logger
from ..models.database import ColumnInfo, DatabaseSchema, TableInfo
from ..schemas.chat import QueryResult

logger = get_logger(__name__)

# Query timeout in milliseconds (30 seconds)
QUERY_TIMEOUT_MS = 30000


class DatabaseError(Exception):
    """Custom exception for database operations."""
    pass


class QueryTimeoutError(DatabaseError):
    """Raised when a query exceeds the timeout limit."""
    pass


class PostgresDatabaseService:
    """
    Service for querying PostgreSQL databases (RDS).
    """

    # Identify this as Ipswich database for loading correct examples/glossary
    db_type = 'postgres'
    database_id = 'ipswich'

    def __init__(self) -> None:
        """Initialize the database service."""
        self._settings = get_settings()
        self._conn = None
        self._schema_cache: Optional[DatabaseSchema] = None
        self._loaded_tables: dict = {}  # For compatibility with DuckDB service
        self._init_database()

    def _init_database(self) -> None:
        """Initialize PostgreSQL connection."""
        try:
            # Try connecting without SSL first (RDS in same VPC)
            self._conn = psycopg2.connect(
                host=self._settings.postgres_host,
                port=self._settings.postgres_port,
                user=self._settings.postgres_user,
                password=self._settings.postgres_password,
                database=self._settings.postgres_database,
                connect_timeout=30
            )
            self._conn.autocommit = True
            logger.info(f"PostgreSQL connected to {self._settings.postgres_host}")

            # Pre-populate _loaded_tables for compatibility
            self._refresh_loaded_tables()

        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            raise DatabaseError(f"Failed to connect to PostgreSQL: {str(e)}") from e

    def _refresh_loaded_tables(self) -> None:
        """Refresh the list of loaded tables."""
        if not self._conn:
            return
        try:
            with self._conn.cursor() as cur:
                cur.execute("""
                    SELECT table_name FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                """)
                for (table_name,) in cur.fetchall():
                    self._loaded_tables[table_name] = {"filename": f"{table_name} (RDS)"}
        except Exception as e:
            logger.warning(f"Could not refresh loaded tables: {e}")

    def _ensure_connection(self) -> None:
        """Ensure database connection is alive, reconnect if needed."""
        try:
            if self._conn:
                with self._conn.cursor() as cur:
                    cur.execute("SELECT 1")
        except Exception:
            logger.warning("Connection lost, reconnecting...")
            self._init_database()

    def test_connection(self) -> bool:
        """Test database connectivity."""
        try:
            if self._conn:
                with self._conn.cursor() as cur:
                    cur.execute("SELECT 1")
                return True
            return False
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False

    def get_schema(self, refresh: bool = False) -> DatabaseSchema:
        """Retrieve database schema information."""
        if self._schema_cache is not None and not refresh:
            return self._schema_cache

        logger.info("Fetching database schema...")
        schema = DatabaseSchema(database_name=self._settings.postgres_database)

        if not self._conn:
            return schema

        try:
            with self._conn.cursor() as cur:
                # Get all tables
                cur.execute("""
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                """)
                tables = cur.fetchall()

                # Get approximate row counts from statistics (instant)
                cur.execute("""
                    SELECT relname, reltuples::bigint as row_count
                    FROM pg_class
                    WHERE relnamespace = 'public'::regnamespace
                    AND relkind = 'r'
                """)
                row_counts = {name: count for name, count in cur.fetchall()}

                for (table_name,) in tables:
                    # Get columns
                    cur.execute("""
                        SELECT column_name, data_type, is_nullable
                        FROM information_schema.columns
                        WHERE table_schema = 'public' AND table_name = %s
                        ORDER BY ordinal_position
                    """, (table_name,))
                    columns = cur.fetchall()

                    # Use approximate row count from statistics
                    row_count = row_counts.get(table_name, 0)

                    column_list = []
                    for col_name, col_type, nullable in columns:
                        column_list.append(ColumnInfo(
                            name=col_name,
                            data_type=col_type,
                            is_nullable=nullable == 'YES',
                            is_primary_key=col_name.lower() == 'id',
                        ))

                    schema.tables.append(TableInfo(
                        name=table_name,
                        schema_name='public',
                        columns=column_list,
                        row_count=row_count,
                        description=f"Table {table_name}"
                    ))

        except Exception as e:
            logger.error(f"Failed to get schema: {e}")

        self._schema_cache = schema
        logger.info(f"Schema loaded: {len(schema.tables)} tables")
        return schema

    def execute_query(self, sql: str) -> QueryResult:
        """Execute a SQL query and return results."""
        sql_upper = sql.strip().upper()
        if not sql_upper.startswith("SELECT"):
            return QueryResult(
                columns=[],
                rows=[],
                row_count=0,
                execution_time_ms=0,
                error="Only SELECT queries are allowed."
            )

        dangerous_keywords = [
            "INSERT", "UPDATE", "DELETE", "DROP", "TRUNCATE",
            "ALTER", "CREATE", "EXEC", "EXECUTE", "GRANT", "REVOKE"
        ]
        for keyword in dangerous_keywords:
            if f" {keyword} " in f" {sql_upper} " or sql_upper.startswith(f"{keyword} "):
                return QueryResult(
                    columns=[],
                    rows=[],
                    row_count=0,
                    execution_time_ms=0,
                    error=f"Query contains forbidden keyword: {keyword}"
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
            limited_sql = self._apply_row_limit(sql)

            with self._conn.cursor() as cur:
                # Set query timeout to prevent long-running queries
                cur.execute(f"SET statement_timeout = {QUERY_TIMEOUT_MS}")
                cur.execute(limited_sql)
                columns = [desc[0] for desc in cur.description] if cur.description else []
                rows = cur.fetchall()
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

        except psycopg2.errors.QueryCanceled as e:
            execution_time = (time.time() - start_time) * 1000
            logger.warning(f"Query timed out after {execution_time:.0f}ms")
            return QueryResult(
                columns=[],
                rows=[],
                row_count=0,
                execution_time_ms=round(execution_time, 2),
                error="This question requires analyzing a lot of data. Could you try asking about a specific time period, category, or limit the results? For example: 'Show top 10...' or 'How many... in 2024?'"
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
        """Apply row limit to query."""
        sql_normalized = re.sub(r'\s+', ' ', sql.strip()).upper()
        max_results = self._settings.max_query_results

        if re.search(r'\bLIMIT\s+\d+', sql_normalized, re.IGNORECASE):
            return sql

        return f"{sql.rstrip().rstrip(';')} LIMIT {max_results}"

    def get_loaded_tables(self) -> list[dict]:
        """Get list of all tables."""
        schema = self.get_schema()
        return [
            {
                "name": table.name,
                "filename": f"{table.name} (RDS)",
                "row_count": table.row_count
            }
            for table in schema.tables
        ]

    def get_sample_data(self, table_name: str, limit: int = 5) -> QueryResult:
        """Get sample data from a table."""
        sql = f"SELECT * FROM {table_name} LIMIT {limit}"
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
