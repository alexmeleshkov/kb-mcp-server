# TypeScript

**Version**: 5.2.2
**Ecosystem**: npm / package.json
**Typing**: static

---

## Overview

TypeScript is the frontend language for [[db-chat-nl-master]]. All React components, custom hooks, service functions, and type definitions are written in TypeScript with strict typing. The build tool is Vite 5 with `tsc` for type-checking before each production build.

---

## Characteristics

**Paradigms**:
- Functional (React functional components, custom hooks)
- Module-based (ES modules, named exports throughout)
- Type-first (discriminated union types for SSE events)

**Strengths**:
- Discriminated unions model the 9-variant SSE event stream safely
- Interfaces shared between API layer and component props
- IDE support for catching API contract mismatches at compile time

**Weaknesses**:
- Build step required (tsc + vite build)
- Type-safe streaming requires manual `as` assertions at the parse boundary

**Learning Curve**: medium
**Community Size**: very-large
**Job Market**: excellent

---

## Conventions & Style

### Naming Conventions

- Interfaces: PascalCase with `I`-prefix omitted (`ChatMessage`, `QueryResult`, `StreamEvent`)
- Custom hooks: `use` prefix, camelCase (`useChat`, `useAuth`, `useQueryHistory`)
- API functions: camelCase verbs (`sendMessageStreaming`, `getConversations`, `deleteConversation`)
- Type unions: PascalCase (`StreamEvent`, `ViewMode`, `ProgressStage`)
- Files: camelCase for hooks/services (`useChat.ts`, `api.ts`), PascalCase for components (`ChatContainer.tsx`)

### Code Style

- All API-facing interfaces defined in `frontend/src/types/chat.ts`
- Service functions in `frontend/src/services/api.ts` — all async, return typed promises
- Internal `ApiError` class carries HTTP `status: number` alongside `message`
- `useCallback` used consistently for event handlers and hook functions to prevent unnecessary re-renders
- `useRef` used for mutable state that should not trigger re-renders (`abortControllerRef`, `startTimeRef`, `timerRef`)

### Best Practices

- Discriminated union `StreamEvent` in `api.ts` covers all 9 SSE event types — consumed via `switch (event.type)` in `useChat.ts`
- Auth token stored in `localStorage` under key `'auth_token'`; helper functions `getAuthToken()`, `setAuthToken()`, `removeAuthToken()` centralized in `api.ts`
- `AbortController` wired to each fetch stream so `cancelStream()` cleanly aborts the `ReadableStream` reader
- `crypto.randomUUID()` used for generating client-side message IDs (no external UUID library)

---

## Package Management

**Primary Tool**: npm

```bash
cd frontend && npm install
npm run build   # tsc && vite build
npm run dev     # vite dev server with proxy to FastAPI
```

**Production dependencies** (from `frontend/package.json`):
- `react@^18.2.0` + `react-dom@^18.2.0` — UI framework
- `chart.js@^4.5.1` + `react-chartjs-2@^5.3.1` — query result charts
- `react-markdown@^9.0.1` + `remark-gfm@^4.0.0` — markdown rendering in assistant messages

**Dev dependencies**:
- `typescript@^5.2.2`
- `vite@^5.0.8` + `@vitejs/plugin-react@^4.2.1`
- `@types/react@^18.2.43` + `@types/react-dom@^18.2.17`

---

## Common Patterns

### Discriminated Union SSE Event Types

`frontend/src/services/api.ts` defines 9 separate interfaces each with a literal `type` field, united as:

```typescript
export type StreamEvent =
  | StreamThinkingStartEvent     // { type: 'thinking_start' }
  | StreamThinkingEvent          // { type: 'thinking'; content: string }
  | StreamThinkingEndEvent       // { type: 'thinking_end' }
  | StreamTextEvent              // { type: 'text'; content: string }
  | StreamToolStartEvent         // { type: 'tool_start'; tool, query, reasoning? }
  | StreamToolResultEvent        // { type: 'tool_result'; query, success, rows?, ... }
  | StreamErrorEvent             // { type: 'error'; message: string }
  | StreamDoneEvent              // { type: 'done'; queries[], conversation_id? }
  | StreamHeartbeatEvent         // { type: 'heartbeat' }
  | StreamClarificationEvent     // { type: 'clarification_needed'; question, options, context? }
  | StreamWaitingForClarificationEvent; // { type: 'waiting_for_clarification'; ... }
```

### ReadableStream SSE Parser (no EventSource)

`sendMessageStreaming()` in `api.ts` uses `fetch()` with `response.body.getReader()` and `TextDecoder` to parse SSE manually. This is required because `EventSource` does not support POST requests or custom auth headers:

- `decoder.decode(value, { stream: true })` handles partial UTF-8 chunks
- Lines buffered; `data: ` prefix stripped; JSON parsed per-line
- `AbortSignal` passed to `fetch()` for cancellation

### Context + Hook Auth Pattern

`frontend/src/hooks/useAuth.tsx` exports both `AuthProvider` (wraps app with `AuthContext.Provider`) and `useAuth()` (consumer hook that throws if used outside provider). `App.tsx` wraps with `<AuthProvider>` → `<AuthWrapper>` checks `isAuthenticated` → renders `<AuthPage>` or `<AppContent>`.

### StreamingState Interface in useChat

`useChat.ts` maintains a single `StreamingState` object with 8 fields including `ProgressStage` (`'connecting' | 'thinking' | 'generating_sql' | 'executing_query' | 'processing_results'`), `elapsedMs` updated by `window.setInterval(..., 100)` via `useEffect`, and `clarification: ClarificationRequest | null` for the clarification flow.

### Task Polling with Timeout

`api.ts` exports `pollTaskStatus()` — polls `GET /tasks/{id}` every 1000ms up to 300000ms (5 minutes). Returns the final `ChatResponse` on `status === 'completed'`, throws `ApiError(408)` on timeout. Used by `sendMessage()` when the sync response has `is_async: true`.

### Key reset via chatKey

`App.tsx` uses `chatKey` (integer state) as the `key` prop on `<ChatContainer>`. Incrementing `chatKey` forces React to fully unmount and remount the component — used for "New Chat" to reset all local state without explicit clearing logic.

---

## Testing

No dedicated TypeScript test framework configured in `package.json`. Integration testing handled via the Python `backend/scripts/test_chat.py` smoke test that exercises the streaming endpoint end-to-end.

---

## Performance Tips

1. **useCallback on all handlers**: Every function passed as a prop or used in `useEffect` deps is wrapped in `useCallback` to prevent child re-renders. `sendUserMessage`, `clearChat`, `cancelStream`, `loadConversation` all memoized.

2. **Streaming buffer strategy**: `buffer += decoder.decode(value, { stream: true })` accumulates raw bytes; `buffer.split('\n')` processes complete lines and keeps the last incomplete line for the next chunk — avoids split UTF-8 characters causing parse failures.

3. **useRef for timers**: `timerRef`, `startTimeRef`, and `abortControllerRef` are `useRef` (not `useState`) so timer updates do not cause extra renders. Only `elapsedMs` flows into `streamingState` state.

---

## Common Libraries by Domain

**UI Framework**:
- `react@18.2` + `react-dom@18.2` — SPA with functional components and hooks; no class components

**Data Visualization**:
- `chart.js@4.5.1` + `react-chartjs-2@5.3.1` — Bar/Line/Pie charts for SQL query results in `QueryChart.tsx`

**Content Rendering**:
- `react-markdown@9.0.1` + `remark-gfm@4.0.0` — renders assistant message markdown with GFM tables

**Build**:
- `vite@5.0.8` + `@vitejs/plugin-react@4.2.1` — HMR dev server, production SPA build
- `typescript@5.2.2` — type checking before build (`tsc && vite build`)

---

## Related

**Technologies in this language**: [[react]], [[react-hooks]], [[chartjs]], [[vite]], [[sse]]
**Projects using this**: [[db-chat-nl-master]]
**Code snippets**: See `snippets/typescript/`
