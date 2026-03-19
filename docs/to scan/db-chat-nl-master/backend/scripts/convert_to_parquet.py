#!/usr/bin/env python3
"""
Convert JSON files in S3 to Parquet format for faster queries.

This script:
1. Lists all JSON files in the S3 bucket
2. Downloads each JSON file
3. Converts to Parquet using DuckDB
4. Uploads Parquet back to S3
5. Optionally deletes the original JSON files
"""

import os
import sys
import tempfile
from pathlib import Path

import boto3
import duckdb

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# S3 configuration
AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID')
AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
S3_BUCKET = os.getenv('S3_BUCKET', 'fan-data-json-db')


def get_s3_client():
    """Create S3 client."""
    return boto3.client(
        's3',
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
        region_name=AWS_REGION
    )


def list_json_files(s3_client):
    """List all JSON files in the bucket."""
    response = s3_client.list_objects_v2(Bucket=S3_BUCKET)
    files = []
    for obj in response.get('Contents', []):
        if obj['Key'].endswith('.json'):
            files.append({
                'key': obj['Key'],
                'size': obj['Size'],
                'size_mb': round(obj['Size'] / (1024 * 1024), 1)
            })
    return files


def convert_json_to_parquet(json_path: str, parquet_path: str):
    """Convert JSON file to Parquet using DuckDB."""
    conn = duckdb.connect(':memory:')

    # Read JSON and write to Parquet with compression
    conn.execute(f"""
        COPY (
            SELECT * FROM read_json_auto('{json_path}', ignore_errors=true)
        ) TO '{parquet_path}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """)

    # Get row count for verification
    result = conn.execute(f"SELECT COUNT(*) FROM read_parquet('{parquet_path}')").fetchone()
    row_count = result[0] if result else 0

    conn.close()
    return row_count


def main():
    print("=" * 60)
    print("JSON to Parquet Conversion")
    print(f"Bucket: {S3_BUCKET}")
    print("=" * 60)

    if not all([AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY]):
        print("ERROR: AWS credentials not configured")
        sys.exit(1)

    s3 = get_s3_client()

    # List JSON files
    json_files = list_json_files(s3)

    if not json_files:
        print("No JSON files found in bucket")
        sys.exit(0)

    print(f"\nFound {len(json_files)} JSON files:")
    total_size = 0
    for f in json_files:
        print(f"  - {f['key']} ({f['size_mb']} MB)")
        total_size += f['size_mb']
    print(f"\nTotal: {total_size:.1f} MB")

    # Create temp directory for processing
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        converted = []
        failed = []

        for i, f in enumerate(json_files, 1):
            json_key = f['key']
            base_name = Path(json_key).stem
            parquet_key = f"{base_name}.parquet"

            print(f"\n[{i}/{len(json_files)}] Converting {json_key}...")

            json_path = tmpdir / json_key
            parquet_path = tmpdir / parquet_key

            try:
                # Download JSON
                print(f"  Downloading from S3...")
                s3.download_file(S3_BUCKET, json_key, str(json_path))
                json_size = json_path.stat().st_size / (1024 * 1024)
                print(f"  Downloaded: {json_size:.1f} MB")

                # Convert to Parquet
                print(f"  Converting to Parquet...")
                row_count = convert_json_to_parquet(str(json_path), str(parquet_path))
                parquet_size = parquet_path.stat().st_size / (1024 * 1024)
                compression = (1 - parquet_size / json_size) * 100 if json_size > 0 else 0
                print(f"  Converted: {parquet_size:.1f} MB ({compression:.0f}% smaller)")
                print(f"  Rows: {row_count:,}")

                # Upload Parquet to S3
                print(f"  Uploading to S3...")
                s3.upload_file(str(parquet_path), S3_BUCKET, parquet_key)
                print(f"  Uploaded: s3://{S3_BUCKET}/{parquet_key}")

                converted.append({
                    'json': json_key,
                    'parquet': parquet_key,
                    'rows': row_count,
                    'json_mb': json_size,
                    'parquet_mb': parquet_size
                })

                # Clean up local files
                json_path.unlink()
                parquet_path.unlink()

            except Exception as e:
                print(f"  ERROR: {e}")
                failed.append({'file': json_key, 'error': str(e)})

    # Summary
    print("\n" + "=" * 60)
    print("CONVERSION SUMMARY")
    print("=" * 60)

    if converted:
        total_json = sum(c['json_mb'] for c in converted)
        total_parquet = sum(c['parquet_mb'] for c in converted)
        total_rows = sum(c['rows'] for c in converted)

        print(f"\nConverted: {len(converted)} files")
        print(f"Total rows: {total_rows:,}")
        print(f"JSON size: {total_json:.1f} MB")
        print(f"Parquet size: {total_parquet:.1f} MB")
        print(f"Compression: {(1 - total_parquet/total_json)*100:.0f}%")

        print("\nParquet files uploaded:")
        for c in converted:
            print(f"  - {c['parquet']} ({c['rows']:,} rows, {c['parquet_mb']:.1f} MB)")

    if failed:
        print(f"\nFailed: {len(failed)} files")
        for f in failed:
            print(f"  - {f['file']}: {f['error']}")

    print("\n" + "=" * 60)
    print("NEXT STEPS")
    print("=" * 60)
    print("1. Restart Heroku app: heroku restart -a db-chat-nl-app")
    print("2. The app will automatically use Parquet files (priority over JSON)")
    print("3. Optionally delete JSON files to save storage costs")

    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
