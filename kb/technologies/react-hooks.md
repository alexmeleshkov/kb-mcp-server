# React Hooks

**Category**: Library
**Website**: https://react.dev/reference/react
**Documentation**: https://react.dev/reference/react/hooks

---

## Overview

React Hooks are used throughout the frontend to encapsulate all stateful concerns into custom hooks. The project follows a strict custom-hook pattern: each major feature domain has one hook that owns its state, API calls, and side effects.

---

## db-chat-nl-master Implementation

**Role**: State management and side-effect orchestration for chat, auth, conversation history, and query suggestions.

**Files**:
- `frontend/src/hooks/useChat.ts` — chat state, SSE streaming state machine, message list, abort control
- `frontend/src/hooks/useAuth.tsx` — auth context (`AuthContext`), `AuthProvider`, session management
- `frontend/src/hooks/useQueryHistory.ts` — conversation list from RDS
- `frontend/src/hooks/useSuggestions.ts` — query suggestions based on DB schema

**`useChat` Hook** (`useChat.ts`) — most complex hook in the project:
- State: `messages`, `isLoading`, `error`, `conversationId`, `streamingState` (SSE phase tracker)
- `streamingState` tracks 9 SSE event types: `thinking_start`, `thinking`, `thinking_end`, `text`, `tool_start`, `tool_result`, `error`, `done`, `heartbeat`, `clarification_needed`, `waiting_for_clarification`
- `progressStage` field transitions: `connecting` → `thinking` → `generating_sql` → `executing_query` → `processing_results`
- `AbortController` stored in `abortControllerRef` for cancellation (`cancelStream()`)
- Elapsed timer: `setInterval` every 100ms while `isStreaming=true`, cleared on completion
- `selectClarificationOption(option)` re-triggers `sendUserMessage(option)` as a new user turn

**`useAuth` Hook** (`useAuth.tsx`):
- `AuthContext` with `createContext` — provides `user`, `isLoading`, `isAuthenticated`, `isAdmin`, `login`, `register`, `logout`
- `AuthProvider` checks `localStorage` for existing token on mount, calls `GET /auth/me` to restore session
- `App.tsx` wraps everything in `<AuthProvider>` → `<AuthWrapper>` (renders `<AuthPage>` if not authenticated, `<AppContent>` otherwise)

**Built-in Hooks Used**:
- `useState` — all local component and hook state
- `useEffect` — session restoration on mount, SSE timer management
- `useCallback` — all event handlers (`sendUserMessage`, `cancelStream`, `clearChat`, `selectClarificationOption`)
- `useRef` — `abortControllerRef`, `startTimeRef`, `timerRef` (values that don't trigger re-renders)
- `useContext` — consumed by `useAuth()` throughout the component tree
- `useMemo` — chart data analysis in `QueryChart.tsx` (`analyzeData` and `chartData`)

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[chat-interface]], [[authentication]], [[sse-streaming]]
**Technologies often used with**: [[react]], [[typescript]], [[sse]]
