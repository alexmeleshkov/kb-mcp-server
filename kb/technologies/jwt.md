# JWT (JSON Web Tokens)

**Category**: Security / Authentication
**Website**: https://jwt.io
**Documentation**: https://pyjwt.readthedocs.io

---

## Overview

JWT is used for stateless user authentication. The project implements self-hosted JWT auth using PyJWT, replacing a previous Supabase Auth dependency. Tokens are HS256-signed, stored in localStorage, and sent as Bearer headers.

---

## db-chat-nl-master Implementation

**Role**: Stateless auth tokens — issued on login/register, verified on protected endpoints and SSE stream.

**Files**:
- `backend/app/services/auth.py` — `AuthService`: token creation and verification
- `backend/app/api/auth_routes.py` — login/register/me endpoints that issue tokens
- `frontend/src/hooks/useAuth.tsx` — `AuthProvider`/`useAuth`: token storage and session restoration
- `frontend/src/services/api.ts` — `getAuthToken()`, `setAuthToken()`, `getAuthHeaders()`

**Token Configuration** (in `auth.py`):
```python
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = 24 * 7  # 7 days
```
Secret: `settings.jwt_secret` (env: `JWT_SECRET`, defaults to `"change-this-in-production"`).

**Token Payload**:
```python
{
  'user_id': str,
  'email': str,
  'is_admin': bool,
  'exp': datetime (7 days from issue),
  'iat': datetime
}
```

**Verification** (`AuthService.verify_token`):
- `jwt.decode(token, secret, algorithms=['HS256'])`
- Returns `{'user_id', 'email', 'is_admin'}` on success
- Returns `None` on `ExpiredSignatureError` or `InvalidTokenError` (both logged as warnings)

**Frontend Storage** (`api.ts`):
- `localStorage.getItem('auth_token')` / `localStorage.setItem('auth_token', token)`
- `getAuthHeaders()` returns `{ Authorization: 'Bearer <token>' }` or `{}` if no token

**Session Restoration** (`useAuth.tsx`):
- On mount: reads `localStorage` token → calls `GET /api/v1/auth/me` → sets user in context
- If request fails: removes token from `localStorage`, sets user to `null`

**Auth on SSE Stream** (`routes.py`):
- Reads `Authorization` header from `POST /api/v1/chat/stream`
- Auth is optional: unauthenticated requests still work but don't persist conversations to RDS
- Token presence determines whether to create/link a PostgreSQL conversation record

**No refresh tokens**: tokens are valid for 7 days with no refresh mechanism.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[authentication]]
**Technologies often used with**: [[bcrypt]], [[fastapi]], [[postgresql]], [[react-hooks]]
