#!/usr/bin/env python3
"""
Import Parquet files from S3 into Supabase PostgreSQL.

This script:
1. Downloads Parquet files from S3
2. Creates tables in Supabase PostgreSQL
3. Imports data in batches
4. Creates indexes for fast queries
"""

import os
import sys
import tempfile
from pathlib import Path

import boto3
import duckdb
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

load_dotenv()

# S3 configuration
AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
S3_BUCKET = os.getenv('S3_BUCKET', 'fan-data-json-db')

# AWS RDS PostgreSQL configuration (from .env)
RDS_HOST = os.getenv('POSTGRES_HOST', 'fan-data-db.cbpdozebsgdg.us-east-1.rds.amazonaws.com')
RDS_PORT = int(os.getenv('POSTGRES_PORT', 5432))
RDS_DB = os.getenv('POSTGRES_DATABASE', 'fandata')
RDS_USER = os.getenv('POSTGRES_USER', 'dbadmin')
RDS_PASSWORD = os.getenv('POSTGRES_PASSWORD', 'SecurePass123')

# Batch size for inserts
BATCH_SIZE = 5000

# No row limit - RDS can handle all data
MAX_ROWS_TO_IMPORT = 999999999


def get_s3_client():
    """Create S3 client."""
    return boto3.client(
        's3',
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
        region_name=AWS_REGION
    )


def get_pg_connection():
    """Create PostgreSQL connection to RDS."""
    return psycopg2.connect(
        host=RDS_HOST,
        port=RDS_PORT,
        database=RDS_DB,
        user=RDS_USER,
        password=RDS_PASSWORD,
        connect_timeout=30
    )


def list_parquet_files(s3_client):
    """List all Parquet files in the bucket."""
    response = s3_client.list_objects_v2(Bucket=S3_BUCKET)
    files = []
    for obj in response.get('Contents', []):
        if obj['Key'].endswith('.parquet'):
            files.append({
                'key': obj['Key'],
                'size': obj['Size'],
                'size_mb': round(obj['Size'] / (1024 * 1024), 1)
            })
    return files


def duckdb_type_to_postgres(dtype: str) -> str:
    """Convert DuckDB data type to PostgreSQL."""
    dtype = dtype.upper()

    mapping = {
        'BIGINT': 'BIGINT',
        'INTEGER': 'INTEGER',
        'SMALLINT': 'SMALLINT',
        'TINYINT': 'SMALLINT',
        'DOUBLE': 'DOUBLE PRECISION',
        'FLOAT': 'REAL',
        'REAL': 'REAL',
        'DECIMAL': 'NUMERIC',
        'BOOLEAN': 'BOOLEAN',
        'DATE': 'DATE',
        'TIME': 'TIMESTAMP',  # TIME in DuckDB often has datetime, use TIMESTAMP
        'TIMESTAMP': 'TIMESTAMP',
        'VARCHAR': 'TEXT',
        'UUID': 'TEXT',  # Store UUID as TEXT to avoid conversion issues
        'BLOB': 'BYTEA',
    }

    # Handle parameterized types
    for key, val in mapping.items():
        if dtype.startswith(key):
            return val

    # Default to TEXT for unknown types
    return 'TEXT'


def get_parquet_schema(parquet_path: str) -> list:
    """Get schema from Parquet file using DuckDB."""
    conn = duckdb.connect(':memory:')

    # Use DESCRIBE to get schema (column_name, column_type in newer DuckDB)
    result = conn.execute(f"DESCRIBE SELECT * FROM read_parquet('{parquet_path}')").fetchall()

    # Clean column names (remove prefixes like 'table.column')
    schema = []
    for row in result:
        col_name = row[0]  # First column is always column_name
        col_type = row[1]  # Second column is column_type
        clean_name = col_name.split('.')[-1] if '.' in col_name else col_name
        pg_type = duckdb_type_to_postgres(col_type)
        schema.append((clean_name, pg_type))

    conn.close()
    return schema


def convert_value(val):
    """Convert DuckDB value to PostgreSQL-compatible type."""
    if val is None:
        return None
    # Convert UUID to string
    if hasattr(val, 'hex') or str(type(val)) == "<class 'uuid.UUID'>":
        return str(val)
    # Convert datetime objects
    if hasattr(val, 'isoformat'):
        return val.isoformat() if hasattr(val, 'isoformat') else str(val)
    # Convert Decimal
    if type(val).__name__ == 'Decimal':
        return float(val)
    return val


def read_parquet_data(parquet_path: str, columns: list) -> list:
    """Read all data from Parquet file."""
    conn = duckdb.connect(':memory:')

    # Read all data
    result = conn.execute(f"""
        SELECT * FROM read_parquet('{parquet_path}')
    """).fetchall()

    conn.close()

    # Convert values to PostgreSQL-compatible types
    converted = []
    for row in result:
        converted.append(tuple(convert_value(val) for val in row))

    return converted


def create_table(pg_conn, table_name: str, schema: list):
    """Create table in PostgreSQL."""
    # Build CREATE TABLE statement
    columns_sql = []
    for col_name, col_type in schema:
        # Quote column names to handle reserved words
        columns_sql.append(f'"{col_name}" {col_type}')

    try:
        with pg_conn.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {table_name} CASCADE")
            pg_conn.commit()

            create_sql = f"""
                CREATE TABLE {table_name} (
                    {', '.join(columns_sql)}
                )
            """
            cur.execute(create_sql)
        pg_conn.commit()
    except Exception as e:
        pg_conn.rollback()
        raise e


def insert_data(pg_conn, table_name: str, columns: list, data: list):
    """Insert data into PostgreSQL in batches."""
    if not data:
        return 0

    col_names = [f'"{col[0]}"' for col in columns]
    insert_sql = f"""
        INSERT INTO {table_name} ({', '.join(col_names)})
        VALUES %s
    """

    total_inserted = 0
    try:
        with pg_conn.cursor() as cur:
            for i in range(0, len(data), BATCH_SIZE):
                batch = data[i:i + BATCH_SIZE]
                # Convert data to tuples, handling None values
                batch_tuples = [tuple(row) for row in batch]
                execute_values(cur, insert_sql, batch_tuples, page_size=BATCH_SIZE)
                total_inserted += len(batch)

                if total_inserted % 50000 == 0:
                    print(f"    Inserted {total_inserted:,} rows...")
                    pg_conn.commit()

        pg_conn.commit()
    except Exception as e:
        pg_conn.rollback()
        raise e

    return total_inserted


def create_indexes(pg_conn, table_name: str, columns: list):
    """Create indexes on common columns."""
    # Common columns that benefit from indexing
    index_columns = ['id', 'fan_id', 'email', 'source', 'created_at', 'updated_at']

    col_names = [col[0].lower() for col in columns]

    with pg_conn.cursor() as cur:
        for idx_col in index_columns:
            if idx_col in col_names:
                try:
                    idx_name = f"idx_{table_name}_{idx_col}"
                    cur.execute(f'CREATE INDEX IF NOT EXISTS {idx_name} ON {table_name} ("{idx_col}")')
                    print(f"    Created index on {idx_col}")
                except Exception as e:
                    print(f"    Warning: Could not create index on {idx_col}: {e}")

    pg_conn.commit()


def main():
    print("=" * 60)
    print("Import Parquet to Supabase PostgreSQL")
    print("=" * 60)

    # Test connections
    print("\nTesting connections...")

    try:
        s3 = get_s3_client()
        s3.list_objects_v2(Bucket=S3_BUCKET, MaxKeys=1)
        print("  S3: OK")
    except Exception as e:
        print(f"  S3: FAILED - {e}")
        sys.exit(1)

    try:
        pg_conn = get_pg_connection()
        with pg_conn.cursor() as cur:
            cur.execute("SELECT version()")
            version = cur.fetchone()[0]
        print(f"  PostgreSQL: OK")
        print(f"    {version[:50]}...")
    except Exception as e:
        print(f"  PostgreSQL: FAILED - {e}")
        sys.exit(1)

    # List Parquet files
    parquet_files = list_parquet_files(s3)

    if not parquet_files:
        print("\nNo Parquet files found in S3 bucket")
        sys.exit(0)

    print(f"\nFound {len(parquet_files)} Parquet files:")
    total_size = 0
    for f in parquet_files:
        print(f"  - {f['key']} ({f['size_mb']} MB)")
        total_size += f['size_mb']
    print(f"\nTotal: {total_size:.1f} MB")

    # Process each file
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        imported = []
        failed = []

        for i, f in enumerate(parquet_files, 1):
            parquet_key = f['key']
            table_name = Path(parquet_key).stem

            print(f"\n[{i}/{len(parquet_files)}] Importing {parquet_key} -> {table_name}")

            local_path = tmpdir / parquet_key

            # Create fresh connection for each table to avoid timeout issues
            try:
                table_conn = get_pg_connection()
            except Exception as e:
                print(f"  ERROR connecting: {e}")
                failed.append({'file': parquet_key, 'error': str(e)})
                continue

            try:
                # Download from S3
                print("  Downloading from S3...")
                s3.download_file(S3_BUCKET, parquet_key, str(local_path))

                # Get schema
                print("  Reading schema...")
                schema = get_parquet_schema(str(local_path))
                print(f"    {len(schema)} columns")

                # Create table
                print("  Creating table...")
                create_table(table_conn, table_name, schema)

                # Read data
                print("  Reading Parquet data...")
                data = read_parquet_data(str(local_path), schema)
                print(f"    {len(data):,} rows")

                # Insert data
                if data:
                    print("  Inserting into PostgreSQL...")
                    row_count = insert_data(table_conn, table_name, schema, data)
                    print(f"    Inserted {row_count:,} rows")

                    # Create indexes
                    print("  Creating indexes...")
                    create_indexes(table_conn, table_name, schema)
                else:
                    print("  No data to insert (empty table)")
                    row_count = 0

                imported.append({
                    'table': table_name,
                    'rows': row_count,
                    'columns': len(schema)
                })

                # Clean up
                local_path.unlink()

            except Exception as e:
                print(f"  ERROR: {e}")
                failed.append({'file': parquet_key, 'error': str(e)})
                import traceback
                traceback.print_exc()
            finally:
                try:
                    table_conn.close()
                except:
                    pass

    # Summary
    print("\n" + "=" * 60)
    print("IMPORT SUMMARY")
    print("=" * 60)

    if imported:
        total_rows = sum(t['rows'] for t in imported)
        print(f"\nImported: {len(imported)} tables, {total_rows:,} total rows")
        for t in imported:
            print(f"  - {t['table']}: {t['rows']:,} rows, {t['columns']} columns")

    if failed:
        print(f"\nFailed: {len(failed)} files")
        for f in failed:
            print(f"  - {f['file']}: {f['error']}")

    print("\n" + "=" * 60)
    print("NEXT STEPS")
    print("=" * 60)
    print("1. Update Heroku config: DB_MODE=postgres")
    print("2. Add Supabase PostgreSQL credentials to Heroku")
    print("3. Deploy and test")

    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
