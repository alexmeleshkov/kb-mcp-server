# psycopg2 Connection Pool CRUD Service (No ORM)

**Language**: python
**Technology**: postgresql
**Feature**: conversation-crud
**Source project**: db-chat-nl-master
**Key files**: backend/app/services/app_data.py

---

## Overview

A raw psycopg2 CRUD service that manages `conversations`, `messages`, and
`learned_queries` tables using a `SimpleConnectionPool`. Demonstrates the pool adapter
pattern (same class accepts both a pool and a raw connection), proper `getconn`/`putconn`
lifecycle, parameterized queries with `RETURNING`, and an automatic usage-based eviction
policy for the `learned_queries` table.

This pattern is useful when you want PostgreSQL access without SQLAlchemy — for example
to keep dependencies minimal on a constrained deployment platform, or when you want full
control over the SQL.

## Code

```python
# backend/app/services/app_data.py

import json
from typing import Optional

from ..core.logging import get_logger

logger = get_logger(__name__)


class AppDataService:
    """
    CRUD service for application data stored in RDS PostgreSQL.
    Accepts a psycopg2 SimpleConnectionPool OR a raw connection.
    """

    def __init__(self, db_pool):
        self._db = db_pool

    def _get_connection(self):
        """Get connection from pool or return raw connection."""
        if hasattr(self._db, 'getconn'):
            return self._db.getconn()
        return self._db

    def _put_connection(self, conn):
        """Return connection to pool; no-op for raw connections."""
        if hasattr(self._db, 'putconn'):
            self._db.putconn(conn)

    @property
    def is_available(self) -> bool:
        return self._db is not None

    # ------------------------------------------------------------------
    # Conversations
    # ------------------------------------------------------------------

    def create_conversation(self, user_id: str, title: str = "New Chat") -> Optional[dict]:
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO conversations (user_id, title)
                VALUES (%s, %s)
                RETURNING id, user_id, title, created_at, updated_at
                """,
                (user_id, title)
            )
            row = cur.fetchone()
            conn.commit()
            if row:
                return {
                    'id': str(row[0]), 'user_id': str(row[1]),
                    'title': row[2],
                    'created_at': row[3].isoformat(),
                    'updated_at': row[4].isoformat()
                }
            return None
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to create conversation: {e}")
            return None
        finally:
            cur.close()
            self._put_connection(conn)

    def get_conversations(self, user_id: str, limit: int = 50) -> list:
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, user_id, title, created_at, updated_at
                FROM conversations
                WHERE user_id = %s
                ORDER BY updated_at DESC
                LIMIT %s
                """,
                (user_id, limit)
            )
            return [
                {'id': str(r[0]), 'user_id': str(r[1]), 'title': r[2],
                 'created_at': r[3].isoformat(), 'updated_at': r[4].isoformat()}
                for r in cur.fetchall()
            ]
        except Exception as e:
            logger.error(f"Failed to get conversations: {e}")
            return []
        finally:
            cur.close()
            self._put_connection(conn)

    def delete_conversation(self, conversation_id: str, user_id: str) -> bool:
        """Messages deleted automatically by CASCADE."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "DELETE FROM conversations WHERE id = %s AND user_id = %s",
                (conversation_id, user_id)
            )
            conn.commit()
            return cur.rowcount > 0
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to delete conversation: {e}")
            return False
        finally:
            cur.close()
            self._put_connection(conn)

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------

    def add_message(
        self, conversation_id: str, role: str, content: str, metadata: dict = None
    ) -> Optional[dict]:
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO messages (conversation_id, role, content, metadata)
                VALUES (%s, %s, %s, %s)
                RETURNING id, role, content, metadata, created_at
                """,
                (conversation_id, role, content,
                 json.dumps(metadata) if metadata else None)
            )
            row = cur.fetchone()
            # Keep conversation.updated_at in sync
            cur.execute(
                "UPDATE conversations SET updated_at = NOW() WHERE id = %s",
                (conversation_id,)
            )
            conn.commit()
            if row:
                return {
                    'id': str(row[0]), 'role': row[1], 'content': row[2],
                    'metadata': row[3] or {}, 'created_at': row[4].isoformat()
                }
            return None
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to add message: {e}")
            return None
        finally:
            cur.close()
            self._put_connection(conn)

    # ------------------------------------------------------------------
    # Learned queries (NL→SQL few-shot store)
    # ------------------------------------------------------------------

    def save_learned_query(
        self,
        database_id: str,
        database_type: str,
        question: str,
        sql_query: str,
        success: bool = True,
        execution_time_ms: int = None,
        row_count: int = None,
        error_pattern: str = None
    ) -> Optional[dict]:
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO learned_queries
                  (database_id, database_type, question, sql_query, success,
                   execution_time_ms, row_count, error_pattern)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (database_id, database_type, question, sql_query, success,
                 execution_time_ms, row_count, error_pattern)
            )
            row = cur.fetchone()
            conn.commit()

            # Evict low-usage records to keep the store bounded
            self._cleanup_learned_queries(cur, conn, database_id)

            return {'id': str(row[0])} if row else None
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save learned query: {e}")
            return None
        finally:
            cur.close()
            self._put_connection(conn)

    def get_learned_queries(
        self, database_id: str, success_only: bool = True, limit: int = 100
    ) -> list:
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            query = """
                SELECT id, question, sql_query, execution_time_ms, row_count, usage_count
                FROM learned_queries
                WHERE database_id = %s
            """
            params = [database_id]
            if success_only:
                query += " AND success = true"
            query += " ORDER BY usage_count DESC, last_used_at DESC LIMIT %s"
            params.append(limit)

            cur.execute(query, params)
            return [
                {'id': str(r[0]), 'question': r[1], 'sql': r[2],
                 'execution_time_ms': r[3], 'row_count': r[4], 'usage_count': r[5]}
                for r in cur.fetchall()
            ]
        except Exception as e:
            logger.error(f"Failed to get learned queries: {e}")
            return []
        finally:
            cur.close()
            self._put_connection(conn)

    def increment_query_usage(self, query_id: str) -> bool:
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                UPDATE learned_queries
                SET usage_count = usage_count + 1, last_used_at = NOW()
                WHERE id = %s
                """,
                (query_id,)
            )
            conn.commit()
            return cur.rowcount > 0
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to increment usage: {e}")
            return False
        finally:
            cur.close()
            self._put_connection(conn)

    def _cleanup_learned_queries(self, cur, conn, database_id: str, max_records: int = 100):
        """
        Bounded eviction: keep at most max_records rows per database.
        Deletes oldest rows with the lowest usage_count first.
        """
        cur.execute(
            "SELECT COUNT(*) FROM learned_queries WHERE database_id = %s",
            (database_id,)
        )
        count = cur.fetchone()[0]

        if count > max_records:
            records_to_delete = count - max_records + 10  # delete a small batch, not one-by-one
            cur.execute(
                """
                DELETE FROM learned_queries
                WHERE id IN (
                    SELECT id FROM learned_queries
                    WHERE database_id = %s
                    ORDER BY usage_count ASC, last_used_at ASC
                    LIMIT %s
                )
                """,
                (database_id, records_to_delete)
            )
            conn.commit()


# ---------- Module-level singleton ----------

_app_data_service: Optional[AppDataService] = None


def get_app_data_service(db_pool=None) -> Optional[AppDataService]:
    global _app_data_service
    if _app_data_service is None and db_pool is not None:
        _app_data_service = AppDataService(db_pool)
    return _app_data_service


def init_app_data_service(db_pool) -> AppDataService:
    global _app_data_service
    _app_data_service = AppDataService(db_pool)
    return _app_data_service
```

## How It Works

1. **Pool adapter**: `_get_connection()` checks `hasattr(self._db, 'getconn')` to
   detect a `SimpleConnectionPool`. If present, calls `getconn()` to borrow a
   connection. `_put_connection()` returns it via `putconn()`. This lets the same class
   run in tests with a raw `psycopg2.connect()` result (no pool needed).

2. **`RETURNING` for insert IDs**: All `INSERT` statements include `RETURNING id` (or
   the full row). This avoids a separate `SELECT lastval()` or `SELECT CURRVAL()` call
   and works correctly in the presence of concurrent inserts.

3. **`try/except/finally` discipline**: Every method acquires a connection, does work,
   and releases the connection in `finally`. Exceptions trigger `rollback()` before
   release so the connection is returned to the pool in a clean state.

4. **Cascade delete**: `delete_conversation` relies on the database schema having
   `messages.conversation_id` with `ON DELETE CASCADE`. No explicit message delete is
   needed.

5. **Usage-based eviction**: `_cleanup_learned_queries` is called inside the same
   transaction as `save_learned_query`. When the row count exceeds 100, the 10
   lowest-usage + oldest records are deleted in one batch DELETE using a subquery. Batch
   deletion (10 at a time) avoids the overhead of deleting one row per insert.

6. **Dynamic query construction**: `get_learned_queries` builds the WHERE clause
   dynamically based on `success_only`. Parameterized queries (`%s`) ensure no SQL
   injection even with dynamic clauses.

## Usage

```python
# backend/app/main.py

import psycopg2.pool

pool = psycopg2.pool.SimpleConnectionPool(
    minconn=1, maxconn=10,
    host=settings.rds_host, database=settings.rds_db,
    user=settings.rds_user, password=settings.rds_password,
    sslmode='require'
)

from .services.app_data import init_app_data_service, get_app_data_service
init_app_data_service(pool)

# In route handlers:
app_data = get_app_data_service()
conv = app_data.create_conversation(user_id, title="My first query")
app_data.add_message(conv['id'], "user", "How many fans attended last season?")
```

## Related

- Technology: [[postgresql]]
- Technology: [[psycopg2]]
- Feature: [[conversation-crud]]
- Feature: [[learning-store]]
- Project: [[db-chat-nl-master]]
