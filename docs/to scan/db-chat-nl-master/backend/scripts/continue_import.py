#!/usr/bin/env python3
"""Continue importing remaining tables to RDS."""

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

# S3
AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
S3_BUCKET = os.getenv('S3_BUCKET', 'fan-data-json-db')

# RDS
RDS_HOST = os.getenv('POSTGRES_HOST')
RDS_PORT = int(os.getenv('POSTGRES_PORT', 5432))
RDS_DB = os.getenv('POSTGRES_DATABASE')
RDS_USER = os.getenv('POSTGRES_USER')
RDS_PASSWORD = os.getenv('POSTGRES_PASSWORD')

BATCH_SIZE = 2000

# Expected row counts from Parquet files
EXPECTED_COUNTS = {
    'communication': 11679284,
    'fan': 472596,
    'fan_attribute': 14053846,
    'fan_gdpr': 472596,
    'fan_permission': 2424982,
    'fan_permission_source': 4200355,
    'fan_source': 963631,
    'loyalty': 0,
    'membership': 128327,
    'merchandise': 871721,
    'other': 136147,
    'ticket': 3685192
}


def get_conn():
    return psycopg2.connect(
        host=RDS_HOST, port=RDS_PORT, database=RDS_DB,
        user=RDS_USER, password=RDS_PASSWORD, connect_timeout=60
    )


def get_current_counts():
    """Get current row counts from RDS."""
    conn = get_conn()
    cur = conn.cursor()

    # Get all tables
    cur.execute("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema = 'public'
    """)
    tables = [t[0] for t in cur.fetchall()]

    counts = {}
    for t in tables:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        counts[t] = cur.fetchone()[0]

    conn.close()
    return counts


def get_parquet_schema(path):
    conn = duckdb.connect(':memory:')
    result = conn.execute(f"DESCRIBE SELECT * FROM read_parquet('{path}')").fetchall()
    schema = []
    seen_names = set()
    for row in result:
        col_name = row[0].split('.')[-1] if '.' in row[0] else row[0]
        # Handle duplicate column names by adding suffix
        original_name = col_name
        counter = 1
        while col_name in seen_names:
            col_name = f"{original_name}_{counter}"
            counter += 1
        seen_names.add(col_name)

        dtype = row[1].upper()
        # Map types
        if 'INT' in dtype:
            pg_type = 'BIGINT'
        elif 'DOUBLE' in dtype or 'FLOAT' in dtype:
            pg_type = 'DOUBLE PRECISION'
        elif 'BOOL' in dtype:
            pg_type = 'BOOLEAN'
        elif 'DATE' in dtype or 'TIME' in dtype or 'STAMP' in dtype:
            pg_type = 'TIMESTAMP'
        else:
            pg_type = 'TEXT'
        schema.append((col_name, pg_type))
    conn.close()
    return schema


def read_parquet(path):
    conn = duckdb.connect(':memory:')
    result = conn.execute(f"SELECT * FROM read_parquet('{path}')").fetchall()
    conn.close()
    # Convert values
    converted = []
    for row in result:
        new_row = []
        for val in row:
            if val is None:
                new_row.append(None)
            elif hasattr(val, 'hex'):  # UUID
                new_row.append(str(val))
            elif hasattr(val, 'isoformat'):  # datetime
                new_row.append(val.isoformat())
            else:
                new_row.append(val)
        converted.append(tuple(new_row))
    return converted


def import_table(table_name, s3_key):
    """Import a single table."""
    print(f"\n{'='*60}")
    print(f"Importing {table_name}")
    print('='*60)

    s3 = boto3.client('s3',
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
        region_name=AWS_REGION
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        local_path = Path(tmpdir) / s3_key

        print("  Downloading from S3...")
        s3.download_file(S3_BUCKET, s3_key, str(local_path))

        print("  Reading schema...")
        schema = get_parquet_schema(str(local_path))
        print(f"    {len(schema)} columns")

        print("  Reading data...")
        data = read_parquet(str(local_path))
        print(f"    {len(data):,} rows")

        if not data:
            print("  Empty table, skipping")
            return 0

        # Create fresh connection
        conn = get_conn()
        cur = conn.cursor()

        # Drop and recreate table
        print("  Creating table...")
        cur.execute(f"DROP TABLE IF EXISTS {table_name} CASCADE")
        conn.commit()

        cols_sql = ', '.join([f'"{c}" {t}' for c, t in schema])
        cur.execute(f"CREATE TABLE {table_name} ({cols_sql})")
        conn.commit()

        # Insert data
        print("  Inserting data...")
        col_names = ', '.join([f'"{c}"' for c, _ in schema])
        insert_sql = f"INSERT INTO {table_name} ({col_names}) VALUES %s"

        total = 0
        for i in range(0, len(data), BATCH_SIZE):
            batch = data[i:i + BATCH_SIZE]
            execute_values(cur, insert_sql, batch, page_size=BATCH_SIZE)
            conn.commit()  # Commit each batch
            total += len(batch)
            if total % 100000 == 0:
                print(f"    {total:,} rows...")

        print(f"  Inserted {total:,} rows")

        # Create indexes
        print("  Creating indexes...")
        for col, _ in schema:
            if col.lower() in ['id', 'fan_id', 'email', 'source']:
                try:
                    cur.execute(f'CREATE INDEX IF NOT EXISTS idx_{table_name}_{col} ON {table_name} ("{col}")')
                    conn.commit()
                except:
                    pass

        conn.close()
        return total


def main():
    print("Checking current state...")
    current = get_current_counts()

    print("\nCurrent vs Expected:")
    to_import = []
    for table, expected in EXPECTED_COUNTS.items():
        current_count = current.get(table, 0)
        status = "OK" if current_count >= expected else f"NEED ({current_count:,}/{expected:,})"
        print(f"  {table}: {status}")
        if current_count < expected:
            to_import.append(table)

    if not to_import:
        print("\nAll tables complete!")
        return 0

    print(f"\nTables to import: {to_import}")

    for table in to_import:
        try:
            import_table(table, f"{table}.parquet")
        except Exception as e:
            print(f"  ERROR: {e}")
            import traceback
            traceback.print_exc()

    # Final check
    print("\n" + "="*60)
    print("FINAL STATUS")
    print("="*60)
    final = get_current_counts()
    total = 0
    for table, expected in EXPECTED_COUNTS.items():
        count = final.get(table, 0)
        total += count
        status = "OK" if count >= expected else "INCOMPLETE"
        print(f"  {table}: {count:,} rows [{status}]")
    print(f"\nTotal: {total:,} rows")

    return 0


if __name__ == "__main__":
    sys.exit(main())
