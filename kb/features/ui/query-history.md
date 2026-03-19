# Query History

**uses**: [[react-hooks]]

---

## Overview

Client-side query history stored in `localStorage` under key `db-chat-query-history`. Tracks the last 50 questions asked (regardless of conversation), with recency deduplication and success/failure tracking. Exposed as the `useQueryHistory` custom hook.

**Key characteristics**:
- `localStorage` persistence — survives page refresh, cleared on `clearHistory()`
- Deduplication by case-insensitive question text — re-asking a question moves it to top and updates timestamp
- Capped at 50 items (`MAX_HISTORY_ITEMS`)
- No backend involvement — purely client-side, per-browser
- `successful` flag on each item tracks whether the query returned results

---

## File Structure

```
frontend/src/
  hooks/
    useQueryHistory.ts    # Hook + localStorage I/O + QueryHistoryItem type
```

---

## Implementation Patterns

### 1. useQueryHistory Hook (hooks/useQueryHistory.ts)

**State initialization**: `useState<QueryHistoryItem[]>(() => loadHistory())` — lazy initializer reads `localStorage` once on first render.

**Persistence effect**: `useEffect(() => { saveHistory(history); }, [history])` — writes to `localStorage` on every state change. Uses `JSON.stringify`.

**`addToHistory(question, successful)`**:
1. Trims whitespace — empty strings are rejected
2. Finds existing entry by case-insensitive match
3. If found: moves to index 0, updates `timestamp` to `new Date().toISOString()` and `successful` flag
4. If not found: creates new `{ id: crypto.randomUUID(), question, timestamp, successful }`
5. Slices to `MAX_HISTORY_ITEMS = 50`

**`removeFromHistory(id)`**: filters by `id` string.

**`clearHistory()`**: sets state to `[]`, which triggers the persistence effect to write `[]` to `localStorage`.

**`QueryHistoryItem` type**:
```typescript
interface QueryHistoryItem {
  id: string;
  question: string;
  timestamp: string;   // ISO 8601
  successful: boolean;
}
```

**Error resilience**: both `loadHistory()` and `saveHistory()` wrap in try/catch — silent failure if `localStorage` is unavailable (e.g., private browsing with strict settings).

**Where it's called**: `useChat.ts` calls `addToHistory(question, success)` after each streaming response completes (based on `done` event from SSE stream). The history is not displayed in any visible UI panel in the current sidebar — it is tracked but consumed for autocomplete/suggestion purposes.

---

## Dependencies

**Frontend NPM packages**:
- `react` — `useState`, `useEffect`, `useCallback`
- No external dependencies — `localStorage` and `crypto.randomUUID()` are browser APIs

---

## Integration Points

**Consumer**: `useChat.ts` — calls `addToHistory` with user question and success status after SSE stream completes.

**Storage key**: `'db-chat-query-history'` — hardcoded constant in `useQueryHistory.ts`.

---

## ### db-chat-nl-master Implementation

- History is tracked per-browser — no server-side history API exists
- `MAX_HISTORY_ITEMS = 50` — fixed cap, not configurable
- Used to power the `useSuggestions.ts` hook which surfaces recently asked questions as quick-pick suggestions in the chat input
