#!/usr/bin/env python3
"""
Migration script: Supabase -> RDS PostgreSQL

This script exports data from Supabase and imports into RDS.
Run this before switching fully to RDS.

Usage:
    export SUPABASE_URL="https://xxx.supabase.co"
    export SUPABASE_SERVICE_ROLE_KEY="eyJhbGc..."
    export POSTGRES_HOST="fan-data-db.xxx.rds.amazonaws.com"
    export POSTGRES_USER="dbadmin"
    export POSTGRES_PASSWORD="..."
    export POSTGRES_DATABASE="fandata"

    python scripts/migrate_from_supabase.py
"""

import os
import sys
import json
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from supabase import create_client
    SUPABASE_AVAILABLE = True
except ImportError:
    SUPABASE_AVAILABLE = False
    print("supabase package not installed. Run: pip install supabase")

try:
    import psycopg2
    PSYCOPG2_AVAILABLE = True
except ImportError:
    PSYCOPG2_AVAILABLE = False
    print("psycopg2 not installed. Run: pip install psycopg2-binary")


def get_supabase_client():
    """Create Supabase client."""
    url = os.getenv('SUPABASE_URL')
    key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')

    if not url or not key:
        print("ERROR: Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY environment variables")
        return None

    return create_client(url, key)


def get_rds_connection():
    """Create RDS connection."""
    return psycopg2.connect(
        host=os.getenv('POSTGRES_HOST'),
        port=os.getenv('POSTGRES_PORT', 5432),
        user=os.getenv('POSTGRES_USER'),
        password=os.getenv('POSTGRES_PASSWORD'),
        database=os.getenv('POSTGRES_DATABASE')
    )


def export_from_supabase(client):
    """Export all data from Supabase."""
    data = {
        'users': [],
        'conversations': [],
        'messages': [],
        'learned_queries': []
    }

    print("\n=== Exporting from Supabase ===")

    # Export users (from auth.users - may need special handling)
    # Note: Supabase auth users are in auth.users, not public schema
    # We can't directly access auth.users via data API
    # Users will need to re-register or we export what we can

    # Export conversations
    try:
        result = client.table('conversations').select('*').execute()
        data['conversations'] = result.data or []
        print(f"Conversations: {len(data['conversations'])} records")
    except Exception as e:
        print(f"Conversations: Error - {e}")

    # Export messages
    try:
        result = client.table('messages').select('*').execute()
        data['messages'] = result.data or []
        print(f"Messages: {len(data['messages'])} records")
    except Exception as e:
        print(f"Messages: Error - {e}")

    # Export learned queries
    try:
        result = client.table('learned_queries').select('*').execute()
        data['learned_queries'] = result.data or []
        print(f"Learned queries: {len(data['learned_queries'])} records")
    except Exception as e:
        print(f"Learned queries: Error - {e}")

    return data


def import_to_rds(conn, data):
    """Import data to RDS."""
    cur = conn.cursor()

    print("\n=== Importing to RDS ===")

    # Note: Users from Supabase Auth cannot be directly migrated
    # (password hashes are bcrypt but managed by Supabase)
    # Users will need to re-register
    print("Users: Skipped (users need to re-register with new system)")

    # Import conversations
    if data['conversations']:
        print(f"Importing {len(data['conversations'])} conversations...")
        for conv in data['conversations']:
            try:
                cur.execute("""
                    INSERT INTO conversations (id, user_id, title, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                """, (
                    conv['id'],
                    conv['user_id'],
                    conv['title'],
                    conv['created_at'],
                    conv['updated_at']
                ))
            except Exception as e:
                print(f"  Error: {e}")
        conn.commit()
        print(f"  Done")

    # Import messages
    if data['messages']:
        print(f"Importing {len(data['messages'])} messages...")
        for msg in data['messages']:
            try:
                cur.execute("""
                    INSERT INTO messages (id, conversation_id, role, content, metadata, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                """, (
                    msg['id'],
                    msg['conversation_id'],
                    msg['role'],
                    msg['content'],
                    json.dumps(msg.get('metadata', {})),
                    msg['created_at']
                ))
            except Exception as e:
                print(f"  Error: {e}")
        conn.commit()
        print(f"  Done")

    # Import learned queries
    if data['learned_queries']:
        print(f"Importing {len(data['learned_queries'])} learned queries...")
        for lq in data['learned_queries']:
            try:
                cur.execute("""
                    INSERT INTO learned_queries
                    (id, database_id, database_type, question, sql_query, success,
                     execution_time_ms, row_count, error_pattern, usage_count,
                     created_at, last_used_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                """, (
                    lq['id'],
                    lq['database_id'],
                    lq['database_type'],
                    lq['question'],
                    lq['sql_query'],
                    lq['success'],
                    lq.get('execution_time_ms'),
                    lq.get('row_count'),
                    lq.get('error_pattern'),
                    lq.get('usage_count', 1),
                    lq['created_at'],
                    lq['last_used_at']
                ))
            except Exception as e:
                print(f"  Error: {e}")
        conn.commit()
        print(f"  Done")

    cur.close()


def save_export(data, filename='supabase_export.json'):
    """Save exported data to JSON file."""
    with open(filename, 'w') as f:
        json.dump(data, f, indent=2, default=str)
    print(f"\nExport saved to {filename}")


def main():
    print("=" * 50)
    print("Supabase -> RDS Migration")
    print("=" * 50)

    if not SUPABASE_AVAILABLE:
        print("\nERROR: Install supabase package first")
        sys.exit(1)

    if not PSYCOPG2_AVAILABLE:
        print("\nERROR: Install psycopg2-binary package first")
        sys.exit(1)

    # Connect to Supabase
    sb_client = get_supabase_client()
    if not sb_client:
        sys.exit(1)

    # Export from Supabase
    data = export_from_supabase(sb_client)

    # Save export to file (backup)
    save_export(data)

    # Check if we have anything to import
    total = sum(len(v) for v in data.values())
    if total == 0:
        print("\nNo data to migrate. Supabase appears empty.")
        return

    # Import to RDS
    try:
        conn = get_rds_connection()
        import_to_rds(conn, data)
        conn.close()
        print("\n=== Migration Complete ===")
    except Exception as e:
        print(f"\nERROR connecting to RDS: {e}")
        print("Data has been exported to supabase_export.json")
        print("You can import manually later.")
        sys.exit(1)


if __name__ == '__main__':
    main()
