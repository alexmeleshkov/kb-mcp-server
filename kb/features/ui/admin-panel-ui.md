# Admin Panel UI

**uses**: [[react-hooks]], [[fastapi]], [[jwt]]

---

## Overview

Admin-only tab in the sidebar that lists all users' conversations and opens them read-only in the main content area via `AdminConversationViewer`. The tab is conditionally rendered based on `isAdmin` from `useAuth`. Backend enforces admin access via the `require_admin` FastAPI dependency.

**Key characteristics**:
- Tab visible only when `isAdmin === true` (from JWT `is_admin` claim)
- `AdminPanel` sub-component fetches up to 200 conversations from `GET /admin/conversations`
- Selecting a conversation opens `AdminConversationViewer` in the main area — clearly badged "Admin View (Read-only)"
- No write/delete capabilities exposed in the admin UI — read-only throughout
- Backend: three admin-only endpoints protected by `require_admin` dependency (401/403 on non-admin tokens)

---

## File Structure

```
frontend/src/
  components/
    SidebarTabs.tsx               # AdminPanel sub-component + tab toggle logic
    AdminConversationViewer.tsx   # Full conversation detail view (read-only)
  services/
    api.ts                        # getAdminConversations(), getAdminConversation(), getAdminUsers()

backend/app/
  api/
    admin_routes.py               # GET /admin/conversations, /{id}, /users — require_admin
  services/
    app_data.py                   # get_all_conversations_admin(), get_conversation_admin()
```

---

## Implementation Patterns

### 1. Admin Tab (SidebarTabs.tsx — AdminPanel sub-component)

**Visibility guard**: rendered only when `isAdmin` is truthy from `useAuth()`:
```tsx
{isAdmin && (
  <button className="tab-btn admin-tab" onClick={() => setActiveTab('admin')}>
    Admin
  </button>
)}
```

**Data loading**: `loadConversations()` calls `getAdminConversations(200)` on mount — fetches `GET /admin/conversations?limit=200`. Returns `{ conversations: AdminConversation[] }`.

**`AdminConversation` shape** (api.ts):
```typescript
interface AdminConversation {
  id: string;
  user_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  user_email: string;       // joined from users table
  message_count: number;    // joined count
}
```

**Item display**: each conversation shows `user_email` badge (`.admin-user-badge`), `title`, relative date. Clicking calls `onViewAdminConversation?.(conv.id)` → propagated up to `App.tsx` which renders `AdminConversationViewer`.

**Error state**: retry button shown — re-calls `loadConversations()`.

### 2. AdminConversationViewer (AdminConversationViewer.tsx)

**Props**: `{ conversationId: string; onClose: () => void }`

**Data loading**: calls `getAdminConversation(conversationId)` → `GET /admin/conversations/{id}`. Returns `AdminConversationWithMessages` (includes all messages).

**Loading/error states**: spinner on load, error + "Go Back" button on failure.

**Layout**:
- Header: back-arrow button, "Admin View (Read-only)" badge, conversation title, user email + date
- Messages: scrollable list, each message has role label ("User"/"Assistant"), timestamp, content text
- No input, no send button — truly read-only

**CSS classes**: `.admin-viewer`, `.admin-viewer-header`, `.admin-viewer-badge`, `.admin-viewer-messages`, `.admin-viewer-message.user`, `.admin-viewer-message.assistant`

### 3. Backend Admin Routes (admin_routes.py)

**`require_admin` dependency**: extracts `Authorization: Bearer {token}`, calls `auth.verify_token(token)`, checks `user.get('is_admin')`. Returns 401 if missing/invalid, 403 if not admin.

**Endpoints**:
```
GET /admin/conversations?limit=200
  → app_data.get_all_conversations_admin(limit)
  → {"conversations": [...]}

GET /admin/conversations/{conversation_id}
  → app_data.get_conversation_admin(conversation_id)
  → AdminConversationWithMessages or 404

GET /admin/users
  → app_data.get_all_users()
  → {"users": [...]}
```

All three use `Depends(require_admin)` — admin token required on every request.

**`getAdminUsers()`** is defined in `api.ts` but not rendered in the current UI — the `AdminPanel` component shows conversations only.

---

## User Flows

**Admin views all conversations**:
1. User with `is_admin=true` logs in → `useAuth` decodes JWT, sets `isAdmin=true`
2. "Admin" tab appears in sidebar → user clicks it
3. `AdminPanel` mounts → `GET /admin/conversations?limit=200` with `Authorization: Bearer {token}`
4. List renders with user email badges and conversation titles

**Admin reads a conversation**:
1. Admin clicks a conversation item in the Admin tab
2. `onViewAdminConversation(id)` fires → `App.tsx` sets `adminViewingConversationId`
3. `AdminConversationViewer` renders in main area with `conversationId`
4. `GET /admin/conversations/{id}` fetches full message history
5. Messages rendered in read-only view with role labels
6. "Back to Chat" button → `onClose()` → `App.tsx` clears `adminViewingConversationId`

---

## ### db-chat-nl-master Implementation

- `is_admin` flag set directly in RDS `users` table — no self-service admin promotion
- Admin tab appears only in `SidebarTabs` — no separate admin page or route
- `AdminConversationViewer` reuses the same message rendering pattern as the regular chat view but without input components
- `getAdminUsers()` API function exists but no user management UI is implemented
