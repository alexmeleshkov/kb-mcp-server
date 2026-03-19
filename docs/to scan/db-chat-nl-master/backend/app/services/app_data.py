"""
Application Data Service.
Handles conversations, messages, and learned queries using RDS PostgreSQL.
Replaces Supabase data operations.
"""

import json
from datetime import datetime
from typing import Optional
from uuid import UUID

from ..core.logging import get_logger

logger = get_logger(__name__)


class AppDataService:
    """
    Service for application data storage in RDS PostgreSQL.
    Handles conversations, messages, and learned queries.
    """

    def __init__(self, db_pool):
        """
        Initialize with database connection pool.

        Args:
            db_pool: psycopg2 connection pool or connection
        """
        self._db = db_pool

    def _get_connection(self):
        """Get database connection."""
        if hasattr(self._db, 'getconn'):
            return self._db.getconn()
        return self._db

    def _put_connection(self, conn):
        """Return connection to pool."""
        if hasattr(self._db, 'putconn'):
            self._db.putconn(conn)

    @property
    def is_available(self) -> bool:
        """Check if database is available."""
        return self._db is not None

    # ============ Conversations ============

    def create_conversation(self, user_id: str, title: str = "New Chat") -> Optional[dict]:
        """Create a new conversation for a user."""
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
                    'id': str(row[0]),
                    'user_id': str(row[1]),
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
        """Get all conversations for a user."""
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
            rows = cur.fetchall()

            return [
                {
                    'id': str(row[0]),
                    'user_id': str(row[1]),
                    'title': row[2],
                    'created_at': row[3].isoformat(),
                    'updated_at': row[4].isoformat()
                }
                for row in rows
            ]
        except Exception as e:
            logger.error(f"Failed to get conversations: {e}")
            return []
        finally:
            cur.close()
            self._put_connection(conn)

    def get_conversation(self, conversation_id: str, user_id: str) -> Optional[dict]:
        """Get a specific conversation with messages."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()

            logger.info(f"get_conversation: conv_id={conversation_id}, user_id={user_id}")

            # Get conversation
            cur.execute(
                """
                SELECT id, user_id, title, created_at, updated_at
                FROM conversations
                WHERE id = %s AND user_id = %s
                """,
                (conversation_id, user_id)
            )
            conv_row = cur.fetchone()

            if not conv_row:
                # Debug: check if conversation exists without user filter
                cur.execute("SELECT id, user_id FROM conversations WHERE id = %s", (conversation_id,))
                debug_row = cur.fetchone()
                if debug_row:
                    logger.warning(f"Conversation exists but user mismatch: db_user={debug_row[1]}, request_user={user_id}")
                else:
                    logger.warning(f"Conversation not found in database: {conversation_id}")
                return None

            # Get messages
            cur.execute(
                """
                SELECT id, role, content, metadata, created_at
                FROM messages
                WHERE conversation_id = %s
                ORDER BY created_at ASC
                """,
                (conversation_id,)
            )
            msg_rows = cur.fetchall()

            messages = [
                {
                    'id': str(row[0]),
                    'role': row[1],
                    'content': row[2],
                    'metadata': row[3] or {},
                    'created_at': row[4].isoformat()
                }
                for row in msg_rows
            ]

            return {
                'id': str(conv_row[0]),
                'user_id': str(conv_row[1]),
                'title': conv_row[2],
                'created_at': conv_row[3].isoformat(),
                'updated_at': conv_row[4].isoformat(),
                'messages': messages
            }
        except Exception as e:
            logger.error(f"Failed to get conversation: {e}")
            return None
        finally:
            cur.close()
            self._put_connection(conn)

    def update_conversation_title(self, conversation_id: str, user_id: str, title: str) -> bool:
        """Update conversation title."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                UPDATE conversations
                SET title = %s, updated_at = NOW()
                WHERE id = %s AND user_id = %s
                """,
                (title, conversation_id, user_id)
            )
            conn.commit()
            return cur.rowcount > 0
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to update conversation: {e}")
            return False
        finally:
            cur.close()
            self._put_connection(conn)

    def delete_conversation(self, conversation_id: str, user_id: str) -> bool:
        """Delete a conversation and its messages."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()

            # Messages will be deleted by CASCADE
            cur.execute(
                """
                DELETE FROM conversations
                WHERE id = %s AND user_id = %s
                """,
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

    # ============ Messages ============

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        metadata: dict = None
    ) -> Optional[dict]:
        """Add a message to a conversation."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()

            # Insert message (metadata needs to be JSON serialized)
            metadata_json = json.dumps(metadata) if metadata else None
            cur.execute(
                """
                INSERT INTO messages (conversation_id, role, content, metadata)
                VALUES (%s, %s, %s, %s)
                RETURNING id, role, content, metadata, created_at
                """,
                (conversation_id, role, content, metadata_json)
            )
            row = cur.fetchone()

            # Update conversation timestamp
            cur.execute(
                "UPDATE conversations SET updated_at = NOW() WHERE id = %s",
                (conversation_id,)
            )
            conn.commit()

            if row:
                return {
                    'id': str(row[0]),
                    'role': row[1],
                    'content': row[2],
                    'metadata': row[3] or {},
                    'created_at': row[4].isoformat()
                }
            return None
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to add message: {e}")
            return None
        finally:
            cur.close()
            self._put_connection(conn)

    def get_messages(self, conversation_id: str, limit: int = 100) -> list:
        """Get messages for a conversation."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, role, content, metadata, created_at
                FROM messages
                WHERE conversation_id = %s
                ORDER BY created_at ASC
                LIMIT %s
                """,
                (conversation_id, limit)
            )
            rows = cur.fetchall()

            return [
                {
                    'id': str(row[0]),
                    'role': row[1],
                    'content': row[2],
                    'metadata': row[3] or {},
                    'created_at': row[4].isoformat()
                }
                for row in rows
            ]
        except Exception as e:
            logger.error(f"Failed to get messages: {e}")
            return []
        finally:
            cur.close()
            self._put_connection(conn)

    # ============ Learned Queries ============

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
        """Save a learned query."""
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

            # Cleanup old records
            self._cleanup_learned_queries(cur, conn, database_id)

            if row:
                return {'id': str(row[0])}
            return None
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to save learned query: {e}")
            return None
        finally:
            cur.close()
            self._put_connection(conn)

    def get_learned_queries(
        self,
        database_id: str,
        success_only: bool = True,
        limit: int = 100
    ) -> list:
        """Get learned queries for a database."""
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
            rows = cur.fetchall()

            return [
                {
                    'id': str(row[0]),
                    'question': row[1],
                    'sql': row[2],
                    'execution_time_ms': row[3],
                    'row_count': row[4],
                    'usage_count': row[5]
                }
                for row in rows
            ]
        except Exception as e:
            logger.error(f"Failed to get learned queries: {e}")
            return []
        finally:
            cur.close()
            self._put_connection(conn)

    def get_error_patterns(self, database_id: str, limit: int = 50) -> list:
        """Get error patterns for a database."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT DISTINCT error_pattern
                FROM learned_queries
                WHERE database_id = %s AND success = false AND error_pattern IS NOT NULL
                LIMIT %s
                """,
                (database_id, limit)
            )
            rows = cur.fetchall()
            return [row[0] for row in rows if row[0]]
        except Exception as e:
            logger.error(f"Failed to get error patterns: {e}")
            return []
        finally:
            cur.close()
            self._put_connection(conn)

    def increment_query_usage(self, query_id: str) -> bool:
        """Increment usage count for a query."""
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
        """Remove old, low-usage learned queries."""
        try:
            # Count current records
            cur.execute(
                "SELECT COUNT(*) FROM learned_queries WHERE database_id = %s",
                (database_id,)
            )
            count = cur.fetchone()[0]

            if count > max_records:
                # Delete oldest, lowest-usage records
                records_to_delete = count - max_records + 10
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
                logger.info(f"Cleaned up {cur.rowcount} old learned queries")
        except Exception as e:
            logger.warning(f"Failed to cleanup learned queries: {e}")

    def clear_learned_queries(self, database_id: str) -> int:
        """
        Clear all learned queries for a specific database.
        Use when examples have become incorrect or outdated.

        Returns:
            Number of records deleted
        """
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "DELETE FROM learned_queries WHERE database_id = %s",
                (database_id,)
            )
            deleted = cur.rowcount
            conn.commit()
            logger.info(f"Cleared {deleted} learned queries for {database_id}")
            return deleted
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to clear learned queries: {e}")
            return 0
        finally:
            cur.close()
            self._put_connection(conn)

    # ============ Admin Methods ============

    def get_all_conversations_admin(self, limit: int = 200) -> list:
        """Get all conversations from all users (admin only)."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT c.id, c.user_id, c.title, c.created_at, c.updated_at, u.email,
                       (SELECT COUNT(*) FROM messages WHERE conversation_id = c.id) as message_count
                FROM conversations c
                JOIN app_users u ON c.user_id = u.id
                ORDER BY c.updated_at DESC
                LIMIT %s
                """,
                (limit,)
            )
            rows = cur.fetchall()

            return [
                {
                    'id': str(row[0]),
                    'user_id': str(row[1]),
                    'title': row[2],
                    'created_at': row[3].isoformat(),
                    'updated_at': row[4].isoformat(),
                    'user_email': row[5],
                    'message_count': row[6]
                }
                for row in rows
            ]
        except Exception as e:
            logger.error(f"Failed to get all conversations (admin): {e}")
            return []
        finally:
            cur.close()
            self._put_connection(conn)

    def get_conversation_admin(self, conversation_id: str) -> Optional[dict]:
        """Get a specific conversation with messages (admin only, no user_id check)."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()

            # Get conversation with user email
            cur.execute(
                """
                SELECT c.id, c.user_id, c.title, c.created_at, c.updated_at, u.email
                FROM conversations c
                JOIN app_users u ON c.user_id = u.id
                WHERE c.id = %s
                """,
                (conversation_id,)
            )
            conv_row = cur.fetchone()

            if not conv_row:
                return None

            # Get messages
            cur.execute(
                """
                SELECT id, role, content, metadata, created_at
                FROM messages
                WHERE conversation_id = %s
                ORDER BY created_at ASC
                """,
                (conversation_id,)
            )
            msg_rows = cur.fetchall()

            messages = [
                {
                    'id': str(row[0]),
                    'role': row[1],
                    'content': row[2],
                    'metadata': row[3] or {},
                    'created_at': row[4].isoformat()
                }
                for row in msg_rows
            ]

            return {
                'id': str(conv_row[0]),
                'user_id': str(conv_row[1]),
                'title': conv_row[2],
                'created_at': conv_row[3].isoformat(),
                'updated_at': conv_row[4].isoformat(),
                'user_email': conv_row[5],
                'messages': messages
            }
        except Exception as e:
            logger.error(f"Failed to get conversation (admin): {e}")
            return None
        finally:
            cur.close()
            self._put_connection(conn)

    def get_all_users(self) -> list:
        """Get all users (admin only)."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT u.id, u.email, u.created_at, u.last_login_at, u.is_admin,
                       (SELECT COUNT(*) FROM conversations WHERE user_id = u.id) as conversation_count
                FROM app_users u
                ORDER BY u.created_at DESC
                """
            )
            rows = cur.fetchall()

            return [
                {
                    'id': str(row[0]),
                    'email': row[1],
                    'created_at': row[2].isoformat() if row[2] else None,
                    'last_login_at': row[3].isoformat() if row[3] else None,
                    'is_admin': row[4],
                    'conversation_count': row[5]
                }
                for row in rows
            ]
        except Exception as e:
            logger.error(f"Failed to get all users: {e}")
            return []
        finally:
            cur.close()
            self._put_connection(conn)


# Global instance
_app_data_service: Optional[AppDataService] = None


def get_app_data_service(db_pool=None) -> Optional[AppDataService]:
    """Get or create app data service instance."""
    global _app_data_service
    if _app_data_service is None and db_pool is not None:
        _app_data_service = AppDataService(db_pool)
    return _app_data_service


def init_app_data_service(db_pool) -> AppDataService:
    """Initialize app data service with database pool."""
    global _app_data_service
    _app_data_service = AppDataService(db_pool)
    return _app_data_service
