# Admin Panel

**uses**: [[fastapi]], [[postgresql]], [[jwt]], [[react-hooks]], [[typescript]]

---

## Overview

Admin-only backend endpoints and sidebar UI for viewing all users' conversations with full message content. Protected by `require_admin` FastAPI dependency that checks the `is_admin` claim in the JWT payload. Admin users see an additional "Admin" tab in the sidebar.

**Key characteristics**:
- Single `require_admin` dependency used by all `/admin/*` routes — checks JWT `is_admin` claim
- No separate admin password; admin status stored as `is_admin` boolean in `app_users` table
- Admin tab hidden from non-admin users via `isAdmin` from `useAuth()`
- Admin conversation list loads up to 200 conversations across all users
- Clicking a conversation in admin view opens it in `AdminConversationViewer` component

---

## File Structure

```
backend/app/
  api/
    admin_routes.py        # GET /admin/conversations, /admin/users
  services/
    app_data.py            # get_all_conversations_admin(), get_conversation_admin()
frontend/src/
  components/
    SidebarTabs.tsx        # AdminPanel sub-component inside SidebarTabs
  services/
    api.ts                 # getAdminConversations(), getAdminConversation()
```

---

## Implementation Patterns

### 1. require_admin Dependency (admin_routes.py)

```python
async def require_admin(
    authorization: str = Header(None),
    auth: Optional[AuthService] = Depends(get_auth)
) -> dict:
    if not auth:
        raise HTTPException(status_code=503, detail="Auth service unavailable")
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(status_code=401, detail="Missing authorization token")
    token = authorization.replace('Bearer ', '')
    user = auth.verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    if not user.get('is_admin'):
        raise HTTPException(status_code=403, detail="Admin access required")
    return user
```

### 2. Admin Endpoints (admin_routes.py)

- `GET /admin/conversations?limit=200` → `{"conversations": [...]}` with `user_email` and `message_count` per conversation
- `GET /admin/conversations/{id}` → full conversation with messages, includes `user_email`
- `GET /admin/users` → all users with `conversation_count`

### 3. AppDataService Admin Methods (app_data.py)

**`get_all_conversations_admin(limit=200)`**:
```sql
SELECT c.id, c.user_id, c.title, c.created_at, c.updated_at, u.email,
       (SELECT COUNT(*) FROM messages WHERE conversation_id = c.id) as message_count
FROM conversations c
JOIN app_users u ON c.user_id = u.id
ORDER BY c.updated_at DESC
LIMIT %s
```

**`get_conversation_admin(conversation_id)`**: No `user_id` filter — fetches any conversation regardless of owner. Joins `app_users` to include `user_email`.

**`get_all_users()`**: Includes `conversation_count` subquery.

### 4. Frontend Admin Tab (SidebarTabs.tsx)

**Visibility**: Admin tab button shown only if `isAdmin` from `useAuth()`:
```tsx
{isAdmin && (
  <button className={`tab-btn admin-tab ${activeTab === 'admin' ? 'active' : ''}`}>
    Admin
  </button>
)}
```

**`AdminPanel` component**:
- Loads via `getAdminConversations(200)` on mount
- Shows `user_email` badge + conversation title + relative date
- Click calls `onViewAdminConversation?.(conv.id)` — opens in main content area via `AdminConversationViewer`

---

## Error Handling

- Non-admin JWT: HTTP 403 "Admin access required"
- Missing auth header: HTTP 401 "Missing authorization token"
- Auth service down: HTTP 503 "Auth service unavailable"
- Frontend load failure: shows error state with Retry button in `AdminPanel`

---

## ### db-chat-nl-master Implementation

- `is_admin` set directly in DB — no API to promote users, only via direct SQL
- `AdminConversationViewer` component (`frontend/src/components/AdminConversationViewer.tsx`) renders the full conversation when admin clicks in sidebar
- Admin tab not shown in `SidebarTabs` when user is not logged in or not admin (`isAuthenticated && isAdmin` pattern)
