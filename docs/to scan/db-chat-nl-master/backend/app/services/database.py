"""
Database service for local JSON querying using DuckDB.
Supports multiple JSON file uploads.
"""

import os
import time
import uuid
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

import duckdb

from ..core.config import get_settings
from ..core.logging import get_logger
from ..models.database import ColumnInfo, DatabaseSchema, TableInfo
from ..schemas.chat import QueryResult

logger = get_logger(__name__)

# Directory to store uploaded files
UPLOAD_DIR = Path(__file__).parent.parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


class DatabaseError(Exception):
    """Custom exception for database operations."""
    pass


def _serialize_value(val: Any) -> Any:
    """Convert non-JSON-serializable values to serializable types."""
    if val is None:
        return None
    if isinstance(val, uuid.UUID):
        return str(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, bytes):
        return val.decode('utf-8', errors='replace')
    if isinstance(val, (list, tuple)):
        return [_serialize_value(v) for v in val]
    if isinstance(val, dict):
        return {k: _serialize_value(v) for k, v in val.items()}
    return val


class DatabaseService:
    """
    Service for querying local JSON files using DuckDB.
    Supports loading multiple JSON files as separate tables.
    """

    def __init__(self) -> None:
        """Initialize the database service."""
        self._settings = get_settings()
        self._conn: Optional[duckdb.DuckDBPyConnection] = None
        self._loaded_tables: dict[str, dict] = {}  # table_name -> {path, row_count}
        self._schema_cache: Optional[DatabaseSchema] = None
        self._init_database()

    def _init_database(self) -> None:
        """Initialize DuckDB connection."""
        try:
            # Use in-memory mode on Heroku (or when configured) to avoid file lock issues
            if self._settings.duckdb_in_memory:
                self._conn = duckdb.connect(":memory:")
                logger.info("DuckDB initialized (in-memory mode)")
            else:
                # Use file-based database for large datasets (local development)
                db_path = UPLOAD_DIR / "data.duckdb"
                self._conn = duckdb.connect(str(db_path))
                logger.info("DuckDB initialized (file-based)")

                # First, load existing tables from DuckDB file (cached data)
                self._load_existing_tables()

            # Configure S3 credentials if available
            self._configure_s3()

            # Auto-register S3 files as views (data stays on S3, read on-demand)
            self._register_s3_files()

            # Load default file if exists and not already cached
            default_path = self._settings.data_file_path
            if default_path and os.path.exists(default_path):
                table_name = self._sanitize_table_name(Path(default_path).stem)
                if table_name not in self._loaded_tables:
                    self.load_json_file(default_path, table_name)

            # Load any new JSON files from uploads (skip already cached)
            self._load_uploaded_files()

        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise DatabaseError(f"Failed to initialize database: {str(e)}") from e

    def _configure_s3(self) -> None:
        """Configure S3 credentials in DuckDB."""
        if not self._conn:
            return

        settings = self._settings
        if settings.aws_access_key_id and settings.aws_secret_access_key:
            try:
                self._conn.execute(f"""
                    CREATE SECRET IF NOT EXISTS s3_secret (
                        TYPE S3,
                        KEY_ID '{settings.aws_access_key_id}',
                        SECRET '{settings.aws_secret_access_key}',
                        REGION '{settings.aws_region}'
                    )
                """)
                logger.info("S3 credentials configured in DuckDB")
            except Exception as e:
                logger.warning(f"Failed to configure S3 credentials: {e}")

    def _register_s3_files(self) -> None:
        """Register S3 files - supports both Parquet (fast) and JSON (slower) formats."""
        if not self._conn:
            return

        settings = self._settings
        if not settings.s3_bucket or not settings.aws_access_key_id:
            logger.info("S3 not configured, skipping S3 file registration")
            return

        try:
            import boto3
            s3 = boto3.client(
                's3',
                aws_access_key_id=settings.aws_access_key_id,
                aws_secret_access_key=settings.aws_secret_access_key,
                region_name=settings.aws_region
            )

            response = s3.list_objects_v2(Bucket=settings.s3_bucket)
            contents = response.get('Contents', [])

            # Prefer Parquet files, fall back to JSON
            parquet_files = [obj['Key'] for obj in contents if obj['Key'].endswith('.parquet')]
            json_files = [obj['Key'] for obj in contents if obj['Key'].endswith('.json')]

            if parquet_files:
                logger.info(f"Found {len(parquet_files)} Parquet files in S3 (optimized)")
                files_to_load = parquet_files
                file_format = 'parquet'
            else:
                logger.info(f"Found {len(json_files)} JSON files in S3 (slower queries expected)")
                files_to_load = json_files
                file_format = 'json'

            for filename in files_to_load:
                table_name = self._sanitize_table_name(Path(filename).stem)

                if table_name in self._loaded_tables:
                    continue

                s3_path = f"s3://{settings.s3_bucket}/{filename}"

                try:
                    # Create view based on file format
                    if file_format == 'parquet':
                        # Get column names and create aliases to strip prefixes
                        sample_result = self._conn.execute(f"""
                            SELECT * FROM read_parquet('{s3_path}') LIMIT 1
                        """)
                        raw_columns = [desc[0] for desc in sample_result.description] if sample_result.description else []

                        # Check if columns have prefixes that need stripping
                        needs_aliasing = any('.' in col for col in raw_columns)

                        if needs_aliasing and raw_columns:
                            col_aliases = []
                            for col_name in raw_columns:
                                clean_name = col_name.split('.')[-1] if '.' in col_name else col_name
                                col_aliases.append(f'"{col_name}" AS "{clean_name}"')

                            self._conn.execute(f"""
                                CREATE OR REPLACE VIEW {table_name} AS
                                SELECT {', '.join(col_aliases)}
                                FROM read_parquet('{s3_path}')
                            """)
                        else:
                            self._conn.execute(f"""
                                CREATE OR REPLACE VIEW {table_name} AS
                                SELECT * FROM read_parquet('{s3_path}')
                            """)
                    else:
                        # For JSON, create view with cleaned column names
                        # DuckDB's read_json_auto sometimes prefixes column names with the filename
                        # First, get column names from a sample query
                        sample_result = self._conn.execute(f"""
                            SELECT * FROM read_json_auto('{s3_path}', ignore_errors=true) LIMIT 1
                        """)
                        raw_columns = [desc[0] for desc in sample_result.description] if sample_result.description else []

                        # Build column aliases - strip prefixes like "communication.source" -> "source"
                        col_aliases = []
                        for col_name in raw_columns:
                            clean_name = col_name.split('.')[-1] if '.' in col_name else col_name
                            col_aliases.append(f'"{col_name}" AS "{clean_name}"')

                        # Create view with clean column names directly referencing S3
                        if col_aliases:
                            self._conn.execute(f"""
                                CREATE OR REPLACE VIEW {table_name} AS
                                SELECT {', '.join(col_aliases)}
                                FROM read_json_auto('{s3_path}', ignore_errors=true)
                            """)
                        else:
                            # Fallback if no columns detected
                            self._conn.execute(f"""
                                CREATE OR REPLACE VIEW {table_name} AS
                                SELECT * FROM read_json_auto('{s3_path}', ignore_errors=true)
                            """)

                    self._loaded_tables[table_name] = {
                        "path": s3_path,
                        "sanitized_path": None,
                        "row_count": -1,
                        "filename": f"{filename} (S3 {file_format})",
                        "is_view": True,
                        "format": file_format
                    }
                    logger.info(f"Registered S3 {file_format} view '{table_name}' -> {s3_path}")

                except Exception as e:
                    logger.warning(f"Failed to register S3 view for {filename}: {e}")

        except Exception as e:
            logger.warning(f"Failed to list S3 files: {e}")

    def _load_existing_tables(self) -> None:
        """Load table info from existing DuckDB file (cached tables)."""
        if not self._conn:
            return

        try:
            # Get all tables in DuckDB
            tables = self._conn.execute("SHOW TABLES").fetchall()

            for (table_name,) in tables:
                # Get row count
                result = self._conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
                row_count = result[0] if result else 0

                # Register as loaded (cached)
                self._loaded_tables[table_name] = {
                    "path": "",
                    "sanitized_path": None,
                    "row_count": row_count,
                    "filename": f"{table_name} (cached)"
                }
                logger.info(f"Found cached table '{table_name}' with {row_count} rows")

        except Exception as e:
            logger.warning(f"Could not load existing tables: {e}")

    def _load_uploaded_files(self) -> None:
        """Load new JSON files from uploads directory (skip cached)."""
        for file_path in UPLOAD_DIR.glob("*.json"):
            # Skip sanitized files
            if "_sanitized" in file_path.stem:
                continue

            table_name = self._sanitize_table_name(file_path.stem)

            # Skip if already cached in DuckDB
            if table_name in self._loaded_tables:
                logger.info(f"Skipping {file_path.name} - already cached")
                continue

            try:
                self.load_json_file(str(file_path), table_name)
            except Exception as e:
                logger.warning(f"Failed to load {file_path}: {e}")

    def _sanitize_json_file(self, file_path: str) -> str:
        """
        Sanitize JSON file by removing control characters from string values.
        Returns path to sanitized file.
        """
        import json
        import re

        try:
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()

            # Remove control characters (except \n, \r, \t which are valid in JSON)
            # This regex removes control chars inside the file
            def clean_string(s):
                # Remove control characters except valid escape sequences
                return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', s)

            content = clean_string(content)

            # Try to parse and re-serialize to ensure valid JSON
            data = json.loads(content)

            # Write sanitized version
            sanitized_path = file_path.replace('.json', '_sanitized.json')
            with open(sanitized_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False)

            return sanitized_path

        except json.JSONDecodeError:
            # If JSON parsing fails, return original and let DuckDB handle it
            logger.warning(f"Could not sanitize JSON file: {file_path}")
            return file_path

    def load_json_file(self, file_path: str, table_name: str) -> dict:
        """
        Load a JSON file as a new table.

        Args:
            file_path: Path to JSON file
            table_name: Name for the table

        Returns:
            Dict with table info
        """
        if not self._conn:
            raise DatabaseError("Database connection not available")

        # Sanitize table name
        table_name = self._sanitize_table_name(table_name)

        # Drop existing table if exists
        if table_name in self._loaded_tables:
            self._conn.execute(f"DROP TABLE IF EXISTS {table_name}")

        logger.info(f"Loading JSON data from: {file_path}")

        # Try to sanitize JSON file first
        sanitized_path = self._sanitize_json_file(file_path)
        load_path = sanitized_path if os.path.exists(sanitized_path) else file_path

        try:
            # Create table from JSON with ignore_errors for resilience
            self._conn.execute(f"""
                CREATE TABLE {table_name} AS
                SELECT * FROM read_json_auto('{load_path}', ignore_errors=true)
            """)

            # Get row count
            result = self._conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
            row_count = result[0] if result else 0

            logger.info(f"Loaded {row_count} rows into table '{table_name}'")

            # Clean up column names (remove prefixes like 'tablename.')
            self._clean_column_names(table_name)

            # Store table info (track both original and sanitized paths)
            self._loaded_tables[table_name] = {
                "path": file_path,
                "sanitized_path": sanitized_path if sanitized_path != file_path else None,
                "row_count": row_count,
                "filename": os.path.basename(file_path)
            }

            # Invalidate schema cache
            self._schema_cache = None

            return {
                "table_name": table_name,
                "row_count": row_count,
                "columns": self._get_table_columns(table_name)
            }

        except Exception as e:
            logger.error(f"Failed to load JSON file: {e}")
            raise DatabaseError(f"Failed to load JSON file: {str(e)}") from e

    def _sanitize_table_name(self, name: str) -> str:
        """Sanitize table name for SQL."""
        import re
        # Remove invalid characters, keep alphanumeric and underscore
        name = re.sub(r'[^a-zA-Z0-9_]', '_', name)
        # Ensure starts with letter
        if name and not name[0].isalpha():
            name = 't_' + name
        return name.lower()

    def _clean_column_names(self, table_name: str) -> None:
        """Remove prefixes from column names."""
        if not self._conn:
            return

        columns = self._conn.execute(f"DESCRIBE {table_name}").fetchall()
        for col in columns:
            old_name = col[0]
            if '.' in old_name:
                new_name = old_name.split('.')[-1]
                try:
                    self._conn.execute(
                        f'ALTER TABLE {table_name} RENAME COLUMN "{old_name}" TO "{new_name}"'
                    )
                except Exception:
                    pass

    def _get_table_columns(self, table_name: str) -> list[dict]:
        """Get column info for a table."""
        if not self._conn:
            return []

        columns = self._conn.execute(f"DESCRIBE {table_name}").fetchall()
        return [{"name": col[0], "type": col[1]} for col in columns]

    def remove_table(self, table_name: str) -> bool:
        """Remove a loaded table."""
        if table_name not in self._loaded_tables:
            return False

        if self._conn:
            self._conn.execute(f"DROP TABLE IF EXISTS {table_name}")

        # Remove uploaded files if exists (both original and sanitized)
        file_info = self._loaded_tables.get(table_name, {})
        file_path = file_info.get("path", "")
        sanitized_path = file_info.get("sanitized_path", "")

        for path in [file_path, sanitized_path]:
            if path and path.startswith(str(UPLOAD_DIR)):
                try:
                    os.remove(path)
                except Exception:
                    pass

        del self._loaded_tables[table_name]
        self._schema_cache = None

        return True

    def get_loaded_tables(self) -> list[dict]:
        """Get list of all loaded tables."""
        return [
            {
                "name": name,
                "filename": info.get("filename", ""),
                "row_count": info.get("row_count", 0)
            }
            for name, info in self._loaded_tables.items()
        ]

    def test_connection(self) -> bool:
        """Test database connectivity."""
        try:
            if self._conn:
                self._conn.execute("SELECT 1")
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
        schema = DatabaseSchema(database_name="S3 JSON Data" if self._settings.s3_bucket else "Local JSON Data")

        if not self._conn:
            return schema

        for table_name, table_info in self._loaded_tables.items():
            try:
                # For views, we need to query the view to get column info
                columns_info = self._conn.execute(f"DESCRIBE {table_name}").fetchall()
                row_count = table_info.get("row_count", 0)

                # Format row count for display
                if row_count == -1:
                    row_count_display = "10000+"  # Large table indicator
                else:
                    row_count_display = row_count

                column_list = []
                for col in columns_info:
                    col_name = col[0]
                    col_type = col[1]

                    # Strip table prefix from column names (e.g., "communication.channel" -> "channel")
                    if '.' in col_name:
                        col_name = col_name.split('.')[-1]

                    column_list.append(ColumnInfo(
                        name=col_name,
                        data_type=col_type,
                        is_nullable=True,
                        is_primary_key=col_name.lower() == "id",
                    ))

                is_s3 = table_info.get("is_view", False) or "(S3)" in table_info.get("filename", "")
                source_type = "S3" if is_s3 else "local"

                schema.tables.append(TableInfo(
                    name=table_name,
                    schema_name="main",
                    columns=column_list,
                    row_count=row_count if row_count != -1 else 10000,
                    description=f"Data from {table_info.get('filename', table_name)} [{source_type}]"
                ))

            except Exception as e:
                logger.error(f"Failed to get schema for {table_name}: {e}")

        self._schema_cache = schema
        logger.info(f"Schema loaded: {len(schema.tables)} tables")

        return schema

    def execute_query(self, sql: str) -> QueryResult:
        """Execute a SQL query and return results."""
        sql_upper = sql.strip().upper()
        # Allow SELECT and WITH (CTE) queries
        if not (sql_upper.startswith("SELECT") or sql_upper.startswith("WITH")):
            return QueryResult(
                columns=[],
                rows=[],
                row_count=0,
                execution_time_ms=0,
                error="Only SELECT queries are allowed."
            )
        # CTE must contain SELECT
        if sql_upper.startswith("WITH") and "SELECT" not in sql_upper:
            return QueryResult(
                columns=[],
                rows=[],
                row_count=0,
                execution_time_ms=0,
                error="CTE must contain a SELECT statement."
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
            result = self._conn.execute(limited_sql)
            columns = [desc[0] for desc in result.description] if result.description else []
            rows = result.fetchall()
            row_data = [[_serialize_value(cell) for cell in row] for row in rows]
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
        import re
        # Normalize whitespace for checking
        sql_normalized = re.sub(r'\s+', ' ', sql.strip()).upper()
        max_results = self._settings.max_query_results

        # Check if LIMIT already exists (handles newlines, tabs, etc.)
        if re.search(r'\bLIMIT\s+\d+', sql_normalized, re.IGNORECASE):
            return sql

        return f"{sql.rstrip().rstrip(';')} LIMIT {max_results}"

    def get_sample_data(self, table_name: str, limit: int = 5) -> QueryResult:
        """Get sample data from a table."""
        sql = f"SELECT * FROM {table_name} LIMIT {limit}"
        return self.execute_query(sql)

    def get_all_samples_for_prompt(self, limit_per_table: int = 3) -> dict[str, list[dict]]:
        """
        Get sample rows from all tables for LLM context.

        Returns:
            Dict mapping table_name -> list of row dicts
        """
        samples = {}
        for table_name in self._loaded_tables.keys():
            try:
                result = self.get_sample_data(table_name, limit_per_table)
                if result.rows and result.columns:
                    samples[table_name] = [
                        dict(zip(result.columns, row))
                        for row in result.rows
                    ]
            except Exception as e:
                logger.warning(f"Could not get samples for {table_name}: {e}")
        return samples

    def load_from_s3(self, s3_path: str, table_name: str) -> dict:
        """
        Load a JSON file from S3 directly into DuckDB.

        Args:
            s3_path: S3 path (e.g., s3://bucket/file.json)
            table_name: Name for the table

        Returns:
            Dict with table info
        """
        if not self._conn:
            raise DatabaseError("Database connection not available")

        # Sanitize table name
        table_name = self._sanitize_table_name(table_name)

        # Configure S3 credentials in DuckDB
        settings = self._settings
        if settings.aws_access_key_id and settings.aws_secret_access_key:
            self._conn.execute(f"""
                CREATE SECRET IF NOT EXISTS s3_secret (
                    TYPE S3,
                    KEY_ID '{settings.aws_access_key_id}',
                    SECRET '{settings.aws_secret_access_key}',
                    REGION '{settings.aws_region}'
                )
            """)

        # Drop existing table if exists
        if table_name in self._loaded_tables:
            self._conn.execute(f"DROP TABLE IF EXISTS {table_name}")

        logger.info(f"Loading JSON data from S3: {s3_path}")

        try:
            # Create table from S3 JSON
            self._conn.execute(f"""
                CREATE TABLE {table_name} AS
                SELECT * FROM read_json_auto('{s3_path}', ignore_errors=true)
            """)

            # Get row count
            result = self._conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
            row_count = result[0] if result else 0

            logger.info(f"Loaded {row_count} rows into table '{table_name}' from S3")

            # Store table info
            self._loaded_tables[table_name] = {
                "path": s3_path,
                "sanitized_path": None,
                "row_count": row_count,
                "filename": f"{table_name} (S3)"
            }

            # Invalidate schema cache
            self._schema_cache = None

            return {
                "table_name": table_name,
                "row_count": row_count,
                "columns": self._get_table_columns(table_name)
            }

        except Exception as e:
            logger.error(f"Failed to load from S3: {e}")
            raise DatabaseError(f"Failed to load from S3: {str(e)}") from e
