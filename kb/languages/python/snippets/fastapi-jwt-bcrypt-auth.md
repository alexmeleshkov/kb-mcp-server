# FastAPI JWT + bcrypt Auth Service (Self-Hosted, No External Provider)

**Language**: python
**Technology**: jwt
**Feature**: authentication
**Source project**: db-chat-nl-master
**Key files**: backend/app/services/auth.py, backend/app/api/auth_routes.py

---

## Overview

A complete self-contained authentication service that replaces an external auth provider
(in this case Supabase Auth) with a self-hosted solution. Combines PyJWT HS256 tokens
(7-day expiry) with bcrypt password hashing, a psycopg2 connection-pool adapter, and a
module-level singleton pattern.

Useful when you want JWT auth for a FastAPI app but do not want to depend on Auth0,
Supabase, or other SaaS auth — for example when deploying on Heroku or a VPS where you
already have a PostgreSQL database.

## Code

```python
# backend/app/services/auth.py

import bcrypt
import jwt
from datetime import datetime, timedelta
from typing import Optional

from ..core.config import get_settings
from ..core.logging import get_logger

logger = get_logger(__name__)

JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = 24 * 7  # 1 week


def _get_jwt_secret() -> str:
    return get_settings().jwt_secret


class AuthService:
    """
    JWT-based authentication service.
    Accepts a raw psycopg2 connection OR a SimpleConnectionPool — both work.
    """

    def __init__(self, db_pool):
        self._db = db_pool

    def _get_connection(self):
        """Get connection from pool or return the raw connection."""
        if hasattr(self._db, 'getconn'):
            return self._db.getconn()
        return self._db

    def _put_connection(self, conn):
        """Return connection to pool if pooled, else no-op."""
        if hasattr(self._db, 'putconn'):
            self._db.putconn(conn)

    # ---------- Password helpers ----------

    def hash_password(self, password: str) -> str:
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    def verify_password(self, password: str, password_hash: str) -> bool:
        try:
            return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
        except Exception:
            return False

    # ---------- Token helpers ----------

    def create_token(self, user_id: str, email: str, is_admin: bool = False) -> str:
        payload = {
            'user_id': user_id,
            'email': email,
            'is_admin': is_admin,
            'exp': datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS),
            'iat': datetime.utcnow()
        }
        return jwt.encode(payload, _get_jwt_secret(), algorithm=JWT_ALGORITHM)

    def verify_token(self, token: str) -> Optional[dict]:
        """Returns {'user_id', 'email', 'is_admin'} or None."""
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

    # ---------- User operations ----------

    def register(self, email: str, password: str) -> dict:
        """Returns {'user': ..., 'token': ...} or {'error': ...}."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("SELECT id FROM app_users WHERE email = %s", (email.lower(),))
            if cur.fetchone():
                return {'error': 'Email already registered'}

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
            token = self.create_token(user_id, email)
            return {
                'user': {'id': user_id, 'email': row[1],
                         'created_at': row[2].isoformat()},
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
        """Returns {'user': ..., 'token': ...} or {'error': ...}."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT id, email, password_hash, is_admin FROM app_users WHERE email = %s",
                (email.lower(),)
            )
            row = cur.fetchone()
            if not row:
                return {'error': 'Invalid email or password'}

            user_id, user_email, password_hash, is_admin = (
                str(row[0]), row[1], row[2], row[3]
            )

            if not self.verify_password(password, password_hash):
                return {'error': 'Invalid email or password'}

            cur.execute(
                "UPDATE app_users SET last_login_at = NOW() WHERE id = %s", (user_id,)
            )
            conn.commit()

            token = self.create_token(user_id, user_email, is_admin)
            return {
                'user': {'id': user_id, 'email': user_email, 'is_admin': is_admin},
                'token': token
            }
        except Exception as e:
            logger.error(f"Login error: {e}")
            return {'error': str(e)}
        finally:
            cur.close()
            self._put_connection(conn)

    def get_user(self, user_id: str) -> Optional[dict]:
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
                    'id': str(row[0]), 'email': row[1],
                    'created_at': row[2].isoformat(), 'is_admin': row[3]
                }
            return None
        except Exception as e:
            logger.error(f"Get user error: {e}")
            return None
        finally:
            cur.close()
            self._put_connection(conn)


# ---------- Module-level singleton ----------

_auth_service: Optional[AuthService] = None


def get_auth_service(db_pool=None) -> Optional[AuthService]:
    global _auth_service
    if _auth_service is None and db_pool is not None:
        _auth_service = AuthService(db_pool)
    return _auth_service


def init_auth_service(db_pool) -> AuthService:
    global _auth_service
    _auth_service = AuthService(db_pool)
    return _auth_service
```

## How It Works

1. **Connection pool adapter**: `_get_connection()` / `_put_connection()` detect whether
   `db_pool` is a `SimpleConnectionPool` (has `.getconn()`) or a raw connection. This
   lets the same class work in tests (raw connection) and production (pool).

2. **Password hashing**: `bcrypt.gensalt()` generates a random 128-bit salt each time,
   so identical passwords produce different hashes. Verification uses `bcrypt.checkpw()`
   rather than re-hashing, preventing timing attacks.

3. **Token creation**: The JWT payload includes `exp` (expiry), `iat` (issued-at),
   `user_id`, `email`, and `is_admin`. The `is_admin` flag avoids a DB round-trip on
   every request.

4. **Token verification**: Returns `None` (not raises) for expired or invalid tokens so
   callers can treat `None` as "not authenticated" without try/except everywhere.

5. **Same-password ambiguity**: Both `login` and `register` return `{'error': ...}`
   rather than raising exceptions — the FastAPI route layer checks the key and calls
   `HTTPException` only if the key is present.

6. **Singleton init**: `init_auth_service(db_pool)` is called once at app startup (in
   `main.py`). All route handlers then call `get_auth_service()` with no arguments.

## Usage

```python
# backend/app/api/auth_routes.py

from fastapi import APIRouter, HTTPException
from ..services.auth import get_auth_service

router = APIRouter()

@router.post("/auth/register")
async def register(body: RegisterRequest):
    auth = get_auth_service()
    if not auth:
        raise HTTPException(503, "Auth service unavailable")
    result = auth.register(body.email, body.password)
    if 'error' in result:
        raise HTTPException(400, result['error'])
    return {"user": result['user'], "access_token": result['token']}


@router.post("/auth/login")
async def login(body: LoginRequest):
    auth = get_auth_service()
    result = auth.login(body.email, body.password)
    if 'error' in result:
        raise HTTPException(401, result['error'])
    return {"user": result['user'], "access_token": result['token']}


# Optional auth in streaming endpoint (no Depends — manual extraction)
# backend/app/api/routes.py
async def stream_chat(request: Request, authorization: Optional[str] = Header(None)):
    user_id = None
    auth_service = get_auth_service()
    if authorization and auth_service:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            payload = auth_service.verify_token(parts[1])
            if payload:
                user_id = payload.get('user_id')
    # ... proceed with optional user_id
```

## Related

- Technology: [[jwt]]
- Technology: [[bcrypt]]
- Technology: [[fastapi]]
- Technology: [[postgresql]]
- Feature: [[authentication]]
- Project: [[db-chat-nl-master]]
