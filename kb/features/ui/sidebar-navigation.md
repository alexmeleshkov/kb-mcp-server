# Sidebar Navigation

**Category**: Layout
**Related Projects**: [[db-chat-nl-master]]
**uses**: [[react]], [[react-hooks]], [[typescript]]
**Backend Features**: [[conversation-crud]], [[admin-panel]]

---

## Overview

Tabbed sidebar with two tabs: "Chats" (user's own conversations) and "Admin" (all users' conversations, admin-only). The "Admin" tab is conditionally rendered based on `isAdmin` from `useAuth()`. Conversations are listed with relative dates, can be deleted with confirmation, and clicking navigates to the conversation in the main chat area.

**Key characteristics**:
- Two tabs: `'chats' | 'admin'` (TypeScript `TabType`)
- Admin tab hidden when `!isAdmin` — not just disabled, not rendered at all
- Conversation count badge on Chats tab
- Relative date formatting: "Today", "Yesterday", "X days ago", or locale date
- Delete with browser `confirm()` dialog before API call
- Refresh via `refreshTrigger` prop (incremented by parent on new conversation)

---

## Layout Structure

### Visual Arrangement

```
┌─────────────────────────┐
│ [Chats] [Admin] tabs    │
├─────────────────────────┤
│ ┌─────────────────────┐ │
│ │ Chat title          │ │
│ │ Today           ×   │ │
│ ├─────────────────────┤ │
│ │ Another chat        │ │
│ │ Yesterday       ×   │ │
│ └─────────────────────┘ │
│ (Admin tab: user badges)│
└─────────────────────────┘
```

**Components**:
- **`SidebarTabs`**: main component, tab state management
- **`ChatsList`**: renders user's own conversations
- **`AdminPanel`**: renders all users' conversations (admin only)

**Placement**: Left sidebar, full height, fixed width.

---

## Visual Elements

### Main Components

**Tab Header** (`.tabs-header`):
- **Location**: Top of sidebar
- **Contains**: "Chats" tab button with SVG chat icon + badge, optional "Admin" tab with SVG users icon
- **Badge**: shows `conversations.length` count if > 0

**Chats Tab** (`ChatsList`):
- Each conversation: `.chat-item` with title (`.chat-title`), relative date (`.chat-date`), delete button (`.chat-delete` — "×")
- Click on item: calls `onSelectConversation(id)`
- Delete button: `e.stopPropagation()` + `confirm()` + `deleteConversation(id)` + optimistic removal from state

**Admin Tab** (`AdminPanel`):
- Each item: `.chat-item.admin-item` with `user_email` badge (`.admin-user-badge`), title, relative date
- Click: calls `onViewAdminConversation(id)` — opens in `AdminConversationViewer` in main area
- No delete button in admin view
- Loads max 200 conversations via `getAdminConversations(200)`

### Interactive Elements

**User Actions**:
- Switch tab: click "Chats" or "Admin" → `setActiveTab()`
- Select conversation: click item → parent `App.tsx` receives `onSelectConversation(id)` → passes as `conversationId` to `ChatContainer`
- Delete conversation: click × → `confirm()` → `deleteConversation(id)` → filter from local state
- View admin conversation: click admin item → `onViewAdminConversation(id)` → `App.tsx` renders `AdminConversationViewer`

**Visual States**:
- **Loading**: `.loading-state` with spinner + "Loading..."
- **Empty chats**: `.empty-tab-state` with "No saved chats" + hint
- **Tab active**: `active` CSS class on tab button
- **Admin error**: shows error text + Retry button

---

## User Flows

### Selecting a Saved Conversation

1. User sees list of conversations in Chats tab
2. Clicks a conversation item
3. `onSelectConversation(conv.id)` fires → passed up to `App.tsx`
4. `App.tsx` sets `selectedConversationId` → passes to `ChatContainer` as `conversationId` prop
5. `ChatContainer` `useEffect` triggers `loadConversation(id)` → fetches messages from RDS

### Refreshing After New Chat

1. User sends first message in a new chat → conversation created in RDS
2. Parent `App.tsx` increments `refreshTrigger`
3. `SidebarTabs` `useEffect([refreshTrigger])` calls `fetchConversations()` → reloads list

---

## Integration Points

**Backend Features Used**:
- [[conversation-crud]] — `getConversations()`, `deleteConversation()` API calls
- [[admin-panel]] — `getAdminConversations(200)` for Admin tab

**Technologies**:
- [[react-hooks]] — `useState`, `useEffect`, `useCallback`, `memo`
- [[typescript]] — `TabType`, `Conversation`, `AdminConversation` types from `api.ts`

**Data Flow**:
- Input: `refreshTrigger` prop (number), `isAuthenticated` from `useAuth()`
- Display: conversations list from `GET /conversations`
- Output: `onSelectConversation(id)` callback to parent

---

## Component Hierarchy

```
SidebarTabs
├── div.tabs-header
│   ├── button.tab-btn[chats] (with badge)
│   └── button.tab-btn.admin-tab (if isAdmin)
└── div.tabs-content
    ├── ChatsList (when activeTab === 'chats')
    │   └── div.chat-item[] (with delete button)
    └── AdminPanel (when activeTab === 'admin' && isAdmin)
        └── div.chat-item.admin-item[] (with user badge)
```

---

## Visual Design Patterns

**Color Usage**:
- Tab active state: highlighted via `.tab-btn.active` CSS class
- Admin tab: `.admin-tab` class for distinct styling (Ipswich Town navy)
- User email badge: `.admin-user-badge` — smaller text, distinct color

**Typography**:
- Conversation title: `.chat-title` — truncated with ellipsis via CSS
- Date: `.chat-date` — smaller, muted

**Animations**:
- Loading spinner: `className="loading-spinner"` — CSS animation

---

## Notes

- `SidebarTabs` wrapped in `memo()` to prevent re-renders when parent state changes unrelated to sidebar
- `fetchConversations` wrapped in `useCallback([isAuthenticated])` — stable reference for useEffect
- Admin tab is fully hidden (not rendered) when `!isAdmin`, not just visually hidden
