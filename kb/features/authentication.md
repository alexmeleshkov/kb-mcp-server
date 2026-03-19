# Authentication

**uses**: [[jwt]], [[bcrypt]], [[fastapi]], [[postgresql]], [[react-hooks]], [[typescript]]

---

## Overview

Self-hosted JWT authentication replacing Supabase Auth. Uses bcrypt for password hashing and PyJWT for HS256 tokens with 7-day expiry. Frontend persists token in localStorage and sends as Bearer header. Auth is optional on the chat endpoint — unauthenticated users can still query but their conversations are not persisted.

**Key characteristics**:
- HS256 JWT tokens, 168-hour (7-day) expiry
- bcrypt password hashing via `bcrypt.hashpw()` with `bcrypt.gensalt()`
- `is_admin` flag embedded in JWT payload — admin routes check this claim
- Stateless logout (frontend deletes token; no server-side revocation)
- Register is currently disabled in UI (`mode: AuthMode = 'login'` hardcoded in AuthPage.tsx)

---

## File Structure

```
backend/app/
  services/
    auth.py               # AuthService — bcrypt + JWT operations, DB queries
  api/
    auth_routes.py        # POST /auth/register, /auth/login, GET /auth/me
frontend/src/
  hooks/
    useAuth.tsx           # useAuth() — auth state, login/register/logout
  services/
    api.ts                # login(), register(), getCurrentUser() API calls
```

---

## Implementation Patterns

### 1. AuthService (auth.py)

**Constants**:
```python
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = 24 * 7  # 168 hours = 1 week
```

**Token payload structure**:
```python
{
    'user_id': str,     # UUID as string
    'email': str,
    'is_admin': bool,
    'exp': datetime,    # utcnow() + 168 hours
    'iat': datetime     # utcnow()
}
```

**`register(email, password)`**:
1. Normalizes email to lowercase
2. Checks `SELECT id FROM app_users WHERE email = %s`
3. On duplicate: returns `{'error': 'Email already registered'}`
4. Hashes password: `bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')`
5. `INSERT INTO app_users (email, password_hash) RETURNING id, email, created_at`
6. Creates token with `is_admin=False`
7. Returns `{'user': {...}, 'token': token}`

**`login(email, password)`**:
1. `SELECT id, email, password_hash, is_admin FROM app_users WHERE email = %s`
2. Missing user: returns `{'error': 'Invalid email or password'}` (same message as wrong password — no user enumeration)
3. `bcrypt.checkpw(password.encode('utf-8'), hash.encode('utf-8'))`
4. On success: `UPDATE app_users SET last_login_at = NOW() WHERE id = %s`
5. Token includes actual `is_admin` value from DB

**`verify_token(token)`**:
- Returns `{'user_id', 'email', 'is_admin'}` dict on success
- Returns `None` on `jwt.ExpiredSignatureError` or `jwt.InvalidTokenError`

**Connection pool pattern**: `AuthService` accepts either a psycopg2 pool or direct connection. `_get_connection()` calls `getconn()` if pool, returns as-is otherwise. `_put_connection()` returns to pool if pool.

**Singleton**: `_auth_service: Optional[AuthService] = None` at module level; `get_auth_service()` / `init_auth_service()` manage it.

### 2. Auth Routes (auth_routes.py)

**Routes**:
- `POST /auth/register` → `RegisterRequest(email: EmailStr, password: str)` → `AuthResponse(user, access_token)`
- `POST /auth/login` → `LoginRequest(email, password)` → `AuthResponse(user, access_token)`
- `POST /auth/logout` → requires `get_current_user` dep → `MessageResponse` (stateless, frontend deletes token)
- `GET /auth/me` → requires `get_current_user` dep → `UserResponse(id, email, is_admin)`
- `GET /auth/status` → `{"available": bool, "provider": "jwt"}`

**`get_current_user` dependency**:
1. Requires `Authorization` header
2. Splits `"Bearer <token>"`, validates format
3. Calls `auth.verify_token(token)` — raises HTTP 401 if None
4. Returns `{'id': user_id, 'email', 'is_admin'}`

### 3. Admin guard (admin_routes.py)

**`require_admin` dependency**:
```python
async def require_admin(authorization: str = Header(None), auth = Depends(get_auth)) -> dict:
    ...
    if not user.get('is_admin'):
        raise HTTPException(status_code=403, detail="Admin access required")
    return user
```

Used by all `/admin/*` routes — no separate admin password, uses the same JWT with `is_admin=True` claim.

### 4. Frontend Auth Hook (useAuth.tsx)

**State managed**: `user`, `token`, `isAuthenticated`, `isAdmin`

**`login(email, password)`**: calls `api.login()`, stores token in `localStorage.setItem('auth_token', token)`, updates state.

**`logout()`**: calls `localStorage.removeItem('auth_token')`, clears state.

**Persistence**: On hook init, checks `localStorage.getItem('auth_token')`, calls `getCurrentUser()` to validate and restore session.

**`isAdmin`**: derived from `user.is_admin` field populated from JWT payload via `/auth/me`.

---

## Dependencies

**Backend Python packages**:
- `bcrypt` — password hashing
- `PyJWT` (`import jwt`) — token encode/decode

**Configuration (environment variables)**:
- `JWT_SECRET` — signing secret (accessed via `get_settings().jwt_secret`)

**Database schema** (rds_schema.sql):
```sql
CREATE TABLE app_users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    is_admin BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    last_login_at TIMESTAMPTZ
);
```

---

## Error Handling

- Invalid token: `verify_token()` returns `None` → HTTP 401 "Invalid or expired token"
- Expired token: `jwt.ExpiredSignatureError` caught → `None` → HTTP 401
- Auth service unavailable: HTTP 503 "Authentication service unavailable"
- Duplicate email: HTTP 400 "Email already registered"
- Wrong credentials: HTTP 401 "Invalid email or password" (no distinguishing user-not-found vs wrong-password)

---

## Security Considerations

- Same error message for wrong email and wrong password (prevents user enumeration)
- `last_login_at` tracked in DB for audit trail
- No rate limiting on login attempts (noted as missing in code)
- `is_admin` must be set directly in DB; no API to promote users

---

## ### db-chat-nl-master Implementation

- Replaced Supabase Auth as part of migration to self-hosted RDS
- `JWT_EXPIRATION_HOURS = 168` (7 days) — long-lived tokens, no refresh mechanism
- Registration disabled in UI (`mode: AuthMode = 'login'` hardcoded) — users created by admin only
- Token stored in `localStorage` (not httpOnly cookie) — tradeoff for SPA simplicity
- `JWT_SECRET` loaded from environment via Pydantic `Settings`
