# bcrypt

**Category**: Security / Cryptography Library
**Website**: https://pypi.org/project/bcrypt
**Documentation**: https://github.com/pyca/bcrypt

---

## Overview

bcrypt is used for password hashing in the self-hosted authentication system that replaced Supabase Auth. Only two operations are used: hash on registration and verify on login.

---

## db-chat-nl-master Implementation

**Role**: Password hashing for user registration and login verification.

**File**: `backend/app/services/auth.py` — `AuthService.hash_password()` and `AuthService.verify_password()`

**Usage**:
```python
def hash_password(self, password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(self, password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
```

**Storage**: Hash stored in `app_users.password_hash` column in RDS PostgreSQL. Auto-gensalt used — no explicit work factor configured (bcrypt default).

**Error handling**: `verify_password` catches all exceptions and returns `False` (no exception propagation on invalid hash format).

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[authentication]]
**Technologies often used with**: [[jwt]], [[postgresql]], [[fastapi]]
