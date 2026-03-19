# React

**Category**: Framework / UI Library
**Website**: https://react.dev
**Documentation**: https://react.dev/reference/react

---

## Overview

React 18 is the frontend framework. The project uses functional components exclusively with hooks. The SPA is built by Vite and served as static files from the FastAPI backend in production.

---

## db-chat-nl-master Implementation

**Role**: Single-page application rendering the entire frontend: chat UI, auth pages, data viewer, sidebar.

**Files**:
- `frontend/src/App.tsx` — root component: `AuthProvider` → `AuthWrapper` → `AppContent`
- `frontend/src/components/ChatContainer.tsx` — main chat panel with streaming display
- `frontend/src/components/ChatInput.tsx` — message input with send/cancel controls
- `frontend/src/components/ChatMessage.tsx` — individual message bubble with SQL result tables and chart embedding
- `frontend/src/components/SidebarTabs.tsx` — tabbed sidebar (Chats + Admin tabs)
- `frontend/src/components/AuthPage.tsx` — login/register form
- `frontend/src/components/DataViewer.tsx` — paginated tabular data browser
- `frontend/src/components/QueryChart.tsx` — auto-detected chart renderer

**Component Hierarchy** (`App.tsx`):
```
App
└── AuthProvider          (context)
    └── AuthWrapper       (route guard)
        ├── AuthPage      (if not authenticated)
        └── AppContent    (if authenticated)
            ├── aside.sidebar
            │   ├── SidebarTabs
            │   └── UserMenu
            └── main.main-content
                ├── ChatContainer (default)
                ├── DataViewer    (when table selected)
                └── AdminConversationViewer (admin view mode)
```

**View Mode State** (`AppContent`): `'chat' | 'data' | 'admin-view'` — single state drives which component is shown in `main.main-content`.

**Key Design**: `chatKey` state (incremented counter) — passed as `key` prop to `ChatContainer` to force full remount and reset all chat state on "New Chat" or conversation selection.

**React 18 Features Used**:
- `createContext` / `useContext` — `AuthContext` for auth state across the component tree
- No `StrictMode` in production build (Vite default)
- No `Suspense`/concurrent features — standard synchronous rendering

**SPA Hosting**: FastAPI serves `backend/static/index.html` for all non-API routes via wildcard route `/{full_path:path}`. Assets mounted at `/assets`.

---

---

## ac-module Implementation

**Role**: Core UI framework for a Module Federation remote. All 8 exposed pages and all shared global components are React functional components using hooks. No class components.

**Files** (representative):
- `src/main.jsx` — entry: `ReactDOM.createRoot(...).render(<StrictMode><Router><App /></Router></StrictMode>)`. `BrowserRouter` wraps here; `StrictMode` is active.
- `src/App.jsx` — root `observer()` component; calls `useRoutes(routes(...))` to render the active page; handles loading state (`userStore.userInfo?.id && userToken` → shows `<div>Loading...</div>`)
- `src/Routs.jsx` — builds route config arrays; wraps each page element in `<React.Suspense fallback={<div>Loading...</div>}>` for federation lazy loads
- `src/pages/SignUpFlowsPage/index.jsx` — flow dispatcher: maps `flowInfo.name` → `{ paid, free, invited, stripe, onboarding }` component dict and renders `<Flow ...props />`
- `src/global_components/SubscriptionsContent/SubscriptionsContent.jsx` — uses `React.lazy()` for `CompletePurchaseModal` (loaded only when `modalProps.notification` is truthy)

**Key patterns**:
- `observer()` from `mobx-react-lite` wraps every component that reads MobX store state; plain components are not wrapped
- `React.Suspense` used in two places: route wrapping (for remote federation components) and lazy modal loading
- `useRoutes()` drives the entire routing — no `<Switch>` or `<Route>` JSX
- Style imports at the top of component files: `import './ComponentName.scss'`
- Components from `uiModule` federation remote (Button, Label, EmailInput, etc.) are used throughout as shared UI primitives

**React 18 features used**:
- `ReactDOM.createRoot` — concurrent mode root
- `React.StrictMode` active in dev (from `main.jsx`)
- `React.lazy` + `React.Suspense` for `CompletePurchaseModal`
- No `useTransition`, `useDeferredValue`, or other concurrent primitives

---

## Related

**Used in projects**: [[db-chat-nl-master]], [[ac-module]]
**Features**: [[chat-interface]], [[authentication-page]], [[sidebar-navigation]], [[data-visualization-ui]], [[user-login]], [[user-registration]], [[subscription-purchase]], [[onboarding-flow]]
**Technologies often used with**: [[react-hooks]], [[typescript]], [[vite]], [[chartjs]], [[mobx]], [[react-router-dom]], [[vite-plugin-federation]]
