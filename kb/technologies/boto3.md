# boto3

**Category**: Library / AWS SDK
**Website**: https://boto3.amazonaws.com/v1/documentation/api/latest/index.html
**Documentation**: https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/s3.html

---

## Overview

AWS SDK for Python. Used in this project exclusively for S3 bucket enumeration — listing available JSON/Parquet files to register as DuckDB views at startup.

---

## db-chat-nl-master Implementation

**Role**: S3 file discovery for DuckDB data loading.

**File**: `backend/app/services/database.py` — `DatabaseService._register_s3_files()`

**Usage pattern**: boto3 is imported lazily inside `_register_s3_files()` (not at module level) to avoid import errors when S3 is not configured. Called once at startup to enumerate the S3 bucket.

**What it does**:
1. Creates `boto3.client('s3', ...)` with `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`
2. Calls `s3.list_objects_v2(Bucket=settings.s3_bucket)` to get bucket contents
3. Separates results into `parquet_files` and `json_files` by extension
4. Prefers Parquet over JSON when both exist (better query performance)
5. Passes S3 paths to DuckDB `CREATE OR REPLACE VIEW ... AS SELECT * FROM read_parquet('s3://...')` — boto3 is only used for listing, DuckDB handles actual S3 reads via its built-in S3 extension with `CREATE SECRET`

**S3 credentials in DuckDB**: boto3 and DuckDB both receive the same `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` / `AWS_REGION`. DuckDB uses them via `CREATE SECRET s3_secret` for its own S3 reads.

**Column prefix stripping**: When Parquet files have prefixed column names (e.g., `communication.fan_id`), `DatabaseService._register_s3_files()` runs a sample query, detects `.`-prefixed columns, and creates the view with `AS` aliases to expose clean names.

**Not used for**:
- Uploading files (done via `/database/upload` endpoint, local file storage)
- Reading data (DuckDB's built-in S3 extension handles that)
- Other AWS services (no SNS, SQS, Lambda, etc.)

**Conditional activation**: `_register_s3_files()` returns early if `settings.s3_bucket` or `settings.aws_access_key_id` is empty. boto3 import is skipped entirely if S3 is not configured.

---

## Configuration

| Variable | Description |
|---|---|
| `AWS_ACCESS_KEY_ID` | AWS credentials |
| `AWS_SECRET_ACCESS_KEY` | AWS credentials |
| `AWS_REGION` | Default `"us-east-1"` |
| `S3_BUCKET` | Bucket name containing JSON/Parquet files |

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Technologies often used with**: [[duckdb]], [[fastapi]]
**Features**: [[database-abstraction]]
