# pytest

**Category**: Library / Testing Framework
**Website**: https://pytest.org
**Documentation**: https://docs.pytest.org

---

## Overview

pytest is the test framework for the Python backend. It is used with FastAPI's `TestClient` for integration tests covering auth, conversations, chat, and database endpoints.

---

## db-chat-nl-master Implementation

**Role**: Backend test suite runner — integration tests against FastAPI via `TestClient`.

**File**: `backend/tests/test_api.py`

**Test file**: `backend/tests/test_api.py`

**FastAPI integration**: `TestClient` fixture creates the ASGI app in-process — no live server needed:
```python
@pytest.fixture
def client():
    from app.main import app
    with TestClient(app) as test_client:
        yield test_client
```

**Test classes and coverage**:

| Class | Tests |
|---|---|
| `TestHealthEndpoint` | `GET /api/v1/health` → 200, `status` in `["healthy", "degraded"]` |
| `TestAuthEndpoints` | `/auth/status` → has `available`+`provider`; register validates email format (422); login requires credentials (422); `/auth/me` without token → 401 |
| `TestConversationEndpoints` | list/create conversations without token → 401 |
| `TestChatEndpoint` | chat without message → 422; chat with valid message → 200 (returns `task_id` for async) |
| `TestDatabaseEndpoints` | schema → 200 with `tables` key; tables list → 200 with `tables` key |

**Assertion style**: HTTP status codes + key presence in JSON response. No database mocking — tests run against a fully initialized app instance (DuckDB in-memory mode assumed for test environment).

**What is NOT tested**: SSE streaming (httpx smoke tests handle that separately), authentication-protected routes with valid tokens, admin endpoints.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Technologies often used with**: [[fastapi]]
