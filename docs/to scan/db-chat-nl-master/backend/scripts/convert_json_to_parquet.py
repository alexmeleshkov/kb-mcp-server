#!/usr/bin/env python3
"""
Convert JSON files in S3 to Parquet format for faster queries.

Usage:
    python convert_json_to_parquet.py

Requirements:
    - AWS credentials configured (env vars or ~/.aws/credentials)
    - pip install duckdb boto3

Expected results:
    - 35GB JSON → ~4-5GB Parquet (7-10x compression)
    - Query speed improvement: 100-1000x faster
"""

import os
import sys
import time
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import duckdb
import boto3
from botocore.exceptions import ClientError


def get_s3_credentials():
    """Get S3 credentials from environment."""
    return {
        'aws_access_key_id': os.getenv('AWS_ACCESS_KEY_ID'),
        'aws_secret_access_key': os.getenv('AWS_SECRET_ACCESS_KEY'),
        'region': os.getenv('AWS_REGION', 'us-east-1'),
        'bucket': os.getenv('S3_BUCKET', 'fan-data-json-db')
    }


def setup_duckdb_s3(conn, creds):
    """Configure DuckDB for S3 access."""
    conn.execute("INSTALL httpfs; LOAD httpfs;")
    conn.execute(f"""
        CREATE SECRET IF NOT EXISTS s3_secret (
            TYPE S3,
            KEY_ID '{creds['aws_access_key_id']}',
            SECRET '{creds['aws_secret_access_key']}',
            REGION '{creds['region']}'
        )
    """)
    print("✓ DuckDB S3 configured")


def list_json_files(creds):
    """List all JSON files in S3 bucket."""
    s3 = boto3.client(
        's3',
        aws_access_key_id=creds['aws_access_key_id'],
        aws_secret_access_key=creds['aws_secret_access_key'],
        region_name=creds['region']
    )

    response = s3.list_objects_v2(Bucket=creds['bucket'])
    files = []

    for obj in response.get('Contents', []):
        key = obj['Key']
        if key.endswith('.json'):
            files.append({
                'key': key,
                'size_mb': obj['Size'] / (1024 * 1024)
            })

    return files


def convert_file(conn, creds, json_key):
    """Convert a single JSON file to Parquet."""
    bucket = creds['bucket']
    s3_json_path = f"s3://{bucket}/{json_key}"

    # Create parquet filename
    parquet_key = json_key.replace('.json', '.parquet')
    s3_parquet_path = f"s3://{bucket}/{parquet_key}"

    print(f"\n  Converting: {json_key}")
    print(f"  Source: {s3_json_path}")
    print(f"  Target: {s3_parquet_path}")

    start_time = time.time()

    try:
        # Read JSON and write as Parquet with compression
        conn.execute(f"""
            COPY (
                SELECT * FROM read_json_auto('{s3_json_path}', ignore_errors=true)
            ) TO '{s3_parquet_path}' (
                FORMAT 'parquet',
                COMPRESSION 'zstd',
                ROW_GROUP_SIZE 100000
            )
        """)

        elapsed = time.time() - start_time
        print(f"  ✓ Done in {elapsed:.1f}s")
        return True

    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False


def get_file_sizes(creds):
    """Get sizes of JSON and Parquet files."""
    s3 = boto3.client(
        's3',
        aws_access_key_id=creds['aws_access_key_id'],
        aws_secret_access_key=creds['aws_secret_access_key'],
        region_name=creds['region']
    )

    response = s3.list_objects_v2(Bucket=creds['bucket'])

    json_size = 0
    parquet_size = 0

    for obj in response.get('Contents', []):
        if obj['Key'].endswith('.json'):
            json_size += obj['Size']
        elif obj['Key'].endswith('.parquet'):
            parquet_size += obj['Size']

    return json_size, parquet_size


def main():
    print("=" * 60)
    print("JSON to Parquet Converter")
    print("=" * 60)

    # Get credentials
    creds = get_s3_credentials()

    if not creds['aws_access_key_id']:
        print("\n✗ Error: AWS credentials not found")
        print("  Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY env vars")
        sys.exit(1)

    print(f"\nBucket: {creds['bucket']}")
    print(f"Region: {creds['region']}")

    # Setup DuckDB
    conn = duckdb.connect(':memory:')
    setup_duckdb_s3(conn, creds)

    # List JSON files
    print("\nScanning S3 bucket...")
    json_files = list_json_files(creds)

    if not json_files:
        print("No JSON files found!")
        sys.exit(0)

    print(f"\nFound {len(json_files)} JSON files:")
    total_size = 0
    for f in json_files:
        print(f"  - {f['key']} ({f['size_mb']:.1f} MB)")
        total_size += f['size_mb']

    print(f"\nTotal JSON size: {total_size:.1f} MB ({total_size/1024:.2f} GB)")
    print(f"Expected Parquet size: ~{total_size/7:.1f} MB ({total_size/7/1024:.2f} GB)")

    # Confirm
    print("\n" + "=" * 60)
    response = input("Start conversion? (yes/no): ").strip().lower()

    if response != 'yes':
        print("Cancelled.")
        sys.exit(0)

    # Convert each file
    print("\nStarting conversion...")
    successful = 0
    failed = 0

    for f in json_files:
        if convert_file(conn, creds, f['key']):
            successful += 1
        else:
            failed += 1

    # Summary
    print("\n" + "=" * 60)
    print("CONVERSION COMPLETE")
    print("=" * 60)
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")

    # Show size comparison
    json_size, parquet_size = get_file_sizes(creds)
    print(f"\nJSON total: {json_size / (1024**3):.2f} GB")
    print(f"Parquet total: {parquet_size / (1024**3):.2f} GB")

    if json_size > 0:
        ratio = json_size / parquet_size if parquet_size > 0 else 0
        print(f"Compression ratio: {ratio:.1f}x")

    print("\n✓ Your app will now automatically use Parquet files!")
    print("  Restart your Heroku app to apply: heroku restart -a db-chat-nl-app")


if __name__ == '__main__':
    main()
