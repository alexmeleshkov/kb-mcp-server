"""
JWT Authentication Service.
Replaces Supabase Auth with self-hosted solution.
"""

import bcrypt
import jwt
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from ..core.logging import get_logger
from ..core.config import get_settings

logger = get_logger(__name__)

# JWT settings
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = 24 * 7  # 1 week


def _get_jwt_secret() -> str:
    """Get JWT secret from settings."""
    return get_settings().jwt_secret


class AuthService:
    """
    JWT-based authentication service.
    Uses bcrypt for password hashing and PyJWT for tokens.
    """

    def __init__(self, db_pool):
        """
        Initialize auth service with database connection pool.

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

    def hash_password(self, password: str) -> str:
        """Hash password using bcrypt."""
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    def verify_password(self, password: str, password_hash: str) -> bool:
        """Verify password against hash."""
        try:
            return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
        except Exception:
            return False

    def create_token(self, user_id: str, email: str, is_admin: bool = False) -> str:
        """Create JWT token for user."""
        payload = {
            'user_id': user_id,
            'email': email,
            'is_admin': is_admin,
            'exp': datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS),
            'iat': datetime.utcnow()
        }
        return jwt.encode(payload, _get_jwt_secret(), algorithm=JWT_ALGORITHM)

    def verify_token(self, token: str) -> Optional[dict]:
        """
        Verify JWT token and return payload.

        Returns:
            dict with user_id, email, and is_admin if valid, None otherwise
        """
        try:
            payload = jwt.decode(token, _get_jwt_secret(), algorithms=[JWT_ALGORITHM])
            return {
                'user_id': payload['user_id'],
                'email': payload['email'],
                'is_admin': payload.get('is_admin', False)
            }
        except jwt.ExpiredSignatureError:
            logger.warning("Token expired")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid token: {e}")
            return None

    def register(self, email: str, password: str) -> dict:
        """
        Register a new user.

        Returns:
            dict with 'user' and 'token' on success
            dict with 'error' on failure
        """
        conn = self._get_connection()
        try:
            cur = conn.cursor()

            # Check if email already exists
            cur.execute("SELECT id FROM app_users WHERE email = %s", (email.lower(),))
            if cur.fetchone():
                return {'error': 'Email already registered'}

            # Create user
            password_hash = self.hash_password(password)
            cur.execute(
                """
                INSERT INTO app_users (email, password_hash)
                VALUES (%s, %s)
                RETURNING id, email, created_at
                """,
                (email.lower(), password_hash)
            )
            row = cur.fetchone()
            conn.commit()

            user_id = str(row[0])
            user = {
                'id': user_id,
                'email': row[1],
                'created_at': row[2].isoformat()
            }

            token = self.create_token(user_id, email)

            logger.info(f"User registered: {email}")
            return {
                'user': user,
                'token': token
            }

        except Exception as e:
            conn.rollback()
            logger.error(f"Registration error: {e}")
            return {'error': str(e)}
        finally:
            cur.close()
            self._put_connection(conn)

    def login(self, email: str, password: str) -> dict:
        """
        Login user.

        Returns:
            dict with 'user' and 'token' on success
            dict with 'error' on failure
        """
        conn = self._get_connection()
        try:
            cur = conn.cursor()

            # Find user
            cur.execute(
                "SELECT id, email, password_hash, is_admin FROM app_users WHERE email = %s",
                (email.lower(),)
            )
            row = cur.fetchone()

            if not row:
                return {'error': 'Invalid email or password'}

            user_id, user_email, password_hash, is_admin = str(row[0]), row[1], row[2], row[3]

            # Verify password
            if not self.verify_password(password, password_hash):
                return {'error': 'Invalid email or password'}

            # Update last login
            cur.execute(
                "UPDATE app_users SET last_login_at = NOW() WHERE id = %s",
                (user_id,)
            )
            conn.commit()

            token = self.create_token(user_id, user_email, is_admin)

            logger.info(f"User logged in: {email}")
            return {
                'user': {
                    'id': user_id,
                    'email': user_email,
                    'is_admin': is_admin
                },
                'token': token
            }

        except Exception as e:
            logger.error(f"Login error: {e}")
            return {'error': str(e)}
        finally:
            cur.close()
            self._put_connection(conn)

    def get_user(self, user_id: str) -> Optional[dict]:
        """Get user by ID."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, email, created_at, is_admin FROM app_users WHERE id = %s",
                (user_id,)
            )
            row = cur.fetchone()
            if row:
                return {
                    'id': str(row[0]),
                    'email': row[1],
                    'created_at': row[2].isoformat(),
                    'is_admin': row[3]
                }
            return None
        except Exception as e:
            logger.error(f"Get user error: {e}")
            return None
        finally:
            cur.close()
            self._put_connection(conn)


# Global instance
_auth_service: Optional[AuthService] = None


def get_auth_service(db_pool=None) -> Optional[AuthService]:
    """Get or create auth service instance."""
    global _auth_service
    if _auth_service is None and db_pool is not None:
        _auth_service = AuthService(db_pool)
    return _auth_service


def init_auth_service(db_pool) -> AuthService:
    """Initialize auth service with database pool."""
    global _auth_service
    _auth_service = AuthService(db_pool)
    return _auth_service
