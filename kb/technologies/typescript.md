# TypeScript

**Category**: Language
**Website**: https://www.typescriptlang.org
**Documentation**: https://www.typescriptlang.org/docs

---

## Overview

TypeScript is used throughout the React frontend. The project achieves full type coverage from API response shapes to SSE event unions, component props, and hook return types.

---

## db-chat-nl-master Implementation

**Role**: Type-safe frontend — API response types, SSE event discriminated union, component interfaces.

**Files**:
- `frontend/src/types/chat.ts` — core domain types (`ChatMessage`, `ExecutedQuery`, `TableSchema`, etc.)
- `frontend/src/services/api.ts` — all API function signatures + SSE `StreamEvent` discriminated union
- `frontend/src/hooks/useChat.ts` — `StreamingState`, `ClarificationRequest`, `UseChatResult` interfaces
- `frontend/src/hooks/useAuth.tsx` — `AuthContextType` interface
- `frontend/src/hooks/useQueryHistory.ts` — typed conversation list
- `frontend/src/hooks/useSuggestions.ts` — typed suggestion list

**SSE Event Discriminated Union** (in `api.ts`):
```typescript
export type StreamEvent =
  | StreamThinkingStartEvent    // { type: 'thinking_start' }
  | StreamThinkingEvent         // { type: 'thinking'; content: string }
  | StreamThinkingEndEvent      // { type: 'thinking_end' }
  | StreamTextEvent             // { type: 'text'; content: string }
  | StreamToolStartEvent        // { type: 'tool_start'; tool, query, reasoning? }
  | StreamToolResultEvent       // { type: 'tool_result'; query, success, rows?, columns?, data?[][] }
  | StreamErrorEvent            // { type: 'error'; message: string }
  | StreamDoneEvent             // { type: 'done'; queries[], conversation_id? }
  | StreamHeartbeatEvent        // { type: 'heartbeat' }
  | StreamClarificationEvent    // { type: 'clarification_needed'; question, options, context? }
  | StreamWaitingForClarificationEvent; // { type: 'waiting_for_clarification'; question, options }
```
This union type powers the `switch (event.type)` in `useChat.ts` with exhaustive discrimination.

**API Service Pattern** (`api.ts`):
- Typed `fetchApi<T>(endpoint, options)` generic — single fetch wrapper returning `Promise<T>`
- `ApiError` class with `status: number` field for structured error handling
- All auth API calls include `getAuthHeaders()` — returns `{ Authorization: 'Bearer ...' }` from `localStorage`

**Streaming State Interface** (`useChat.ts`):
```typescript
type ProgressStage = 'connecting' | 'thinking' | 'generating_sql' | 'executing_query' | 'processing_results';
interface StreamingState {
  isStreaming: boolean; currentText: string; currentQuery: string | null;
  queryStatus: 'idle' | 'executing' | 'success' | 'error';
  isThinking: boolean; thinkingText: string; elapsedMs: number;
  progressStage: ProgressStage; clarification: ClarificationRequest | null;
}
```

**Strict Typing of `unknown`**: SSE `data` payloads typed as `unknown[][]` (SQL result rows) rather than `any` — callers must narrow types before use.

---

## Related

**Used in projects**: [[db-chat-nl-master]]
**Features**: [[chat-interface]], [[sse-streaming]], [[authentication-page]]
**Technologies often used with**: [[react]], [[react-hooks]], [[vite]]
