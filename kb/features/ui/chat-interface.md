# Chat Interface

**Category**: Interface
**Related Projects**: [[db-chat-nl-master]]
**uses**: [[react]], [[react-hooks]], [[typescript]], [[sse]]
**Backend Features**: [[natural-language-sql]], [[sse-streaming]], [[conversation-crud]]

---

## Overview

Full-screen chat UI for the NL→SQL interaction. Displays a message history with streaming responses, extended thinking indicators, SQL query result tables, chart visualizations, and a clarification dialog for ambiguous questions. The chat area auto-scrolls as streaming content arrives.

**Key characteristics**:
- SSE streaming with 9-stage visual state machine (connecting → thinking → executing → responding)
- Extended thinking indicator: pulsing clock icon + last 100 chars of thinking text
- Progress messages escalate with elapsed time (5s, 10s, 15s, 20s thresholds)
- Clarification UI: Claude can emit option buttons instead of answering directly
- "Try simpler question" cancel button appears after 15 seconds of streaming

---

## Layout Structure

### Visual Arrangement

```
┌─────────────────────────────────────────────────┐
│  [Empty state OR message list]                  │
│                                                 │
│  ┌──────────────────────────────────────────┐   │
│  │ User: How many fans bought tickets?      │   │
│  └──────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────┐   │
│  │ Assistant: [streaming / complete msg]    │   │
│  │   [SQL code block + result table]        │   │
│  │   [Show Chart] → Bar/Line/Pie            │   │
│  └──────────────────────────────────────────┘   │
│                                                 │
│  [streaming indicator if active]                │
│                                                 │
└─────────────────────────────────────────────────┘
│  [ChatInput — textarea + send button]           │
└─────────────────────────────────────────────────┘
```

**Components**:
- **`ChatContainer`**: outer shell, scrollable message list, streaming state renderer, ChatInput
- **`ChatMessage`**: renders single message (user or assistant with ReactMarkdown + query results)
- **`ChatInput`**: textarea with send button and suggestion chips
- **`QueryResultDisplay`**: SQL + result table + CSV download + chart (inside ChatMessage)
- **`QueryChart`**: Bar/Line/Pie chart toggle (inside QueryResultDisplay)

**Placement**: Main content area, right of sidebar, full height.

---

## Visual Elements

### Main Components

**Empty State**:
- **Location**: Center of chat area when no messages
- **Contains**: SVG chat bubble icon, "Welcome to Fan Data Insights" heading, description, clickable suggestion chips based on loaded tables
- **Purpose**: Onboarding — chips auto-populate suggested questions based on first table's name and columns

**Streaming Indicator** (while `isStreaming && !currentText`):
- **Location**: Below message list, above input
- **Contains**: Spinning SVG gear icon + progress text + optional cancel button
- **Progress messages**: `"Connecting..."` → `"Analyzing your question..."` → `"Generating query..."` → `"Executing query... (Ns)"` → `"Processing results..."` — overridden at 5s/10s/15s/20s with time-based messages

**Thinking Indicator** (`isThinking = true`):
- **Contains**: Pulsing clock SVG + "Thinking deeply..." label + last 100 chars of `thinkingText`
- **Visual style**: Appears above `currentText` during extended thinking phase

**Tool Status Badges**:
- `queryStatus='executing'`: spinning gear + "Executing SQL query..." + elapsed time if >3s
- `queryStatus='success'`: ✓ checkmark + "Query executed successfully"
- `queryStatus='error'`: ✗ mark + "Query failed, retrying..."

**Clarification Request** (`streamingState.clarification`):
- Question text + optional context
- Option buttons — clicking calls `selectClarificationOption(option)` which sends as new user message

### Interactive Elements

**User Actions**:
- Send message: ChatInput submit → `sendUserMessage(content)` → initiates SSE stream
- Cancel stream: "Try simpler question" button (visible after 15s) → `cancelStream()` → AbortController.abort()
- Select suggestion chip: clicks a welcome chip → `handleSendMessage(templated question)`
- Select clarification option: clicks option button → sends option as new message
- Retry after error: "Try Again" button → re-sends last user message

**Visual States**:
- **Default**: Static message list
- **Streaming**: Progress spinner + stage indicators visible; ChatInput disabled
- **Error**: Red error box with "Try Again" button
- **Empty**: Centered empty state with suggestion chips

---

## Responsive Behavior

**Desktop (>1024px)**:
- Chat area fills remaining width after sidebar
- Sidebar width: fixed (styled in CSS)

**Mobile (<768px)**:
- Layout collapses determined by CSS `.chat-container` responsive rules in `index.css`

---

## User Flows

### Sending a Question

1. User types in ChatInput textarea (or clicks a suggestion chip)
2. `handleSendMessage(content)` called
3. User message immediately appended to `messages` state
4. SSE stream starts: spinner shows "Connecting..."
5. `thinking_start` → thinking indicator appears, "Analyzing your question..."
6. `tool_start` → "Executing SQL query..." with elapsed timer
7. `tool_result` → success/error badge
8. `text` events → streaming text appears with blinking cursor `▋`
9. `done` → streaming state clears, final ChatMessage added with query results and chart option

### Clarification Flow

1. Claude emits `clarification_needed` with question + options
2. Option buttons rendered below streaming text
3. `waiting_for_clarification` event → streaming stops, buttons stay visible
4. User clicks option → `selectClarificationOption(option)` → `sendUserMessage(option)` → new stream starts

### Loading a Saved Conversation

1. User clicks conversation in sidebar → `onSelectConversation(id)` called in `App.tsx`
2. `ChatContainer` receives `conversationId` prop change
3. `useEffect` triggers `loadConversation(id)` → `GET /conversations/{id}`
4. Messages loaded and displayed; no streaming starts

---

## Integration Points

**Backend Features Used**:
- [[sse-streaming]] — `sendMessageStreaming()` in `api.ts` consumes the SSE stream
- [[natural-language-sql]] — the LLM service generates SQL responses streamed here
- [[conversation-crud]] — `loadConversation()` fetches full message history

**Technologies**:
- [[react-hooks]] — `useChat()`, `useSuggestions()`, `useRef`, `useEffect`, `useState`
- [[typescript]] — `ChatMessage`, `StreamingState`, `ExecutedQuery` types
- [[sse]] — `sendMessageStreaming()` uses `fetch` + `ReadableStream`

**Data Flow**:
- Input: user text string from `ChatInput`
- Processing: `useChat` state machine tracks streaming events
- Output: `messages[]` array displayed as `ChatMessage` components, `executedQueries[]` shown as result tables

---

## Component Hierarchy

```
ChatContainer
├── div.chat-messages
│   ├── div.empty-state (when no messages)
│   │   └── div.welcome-chips (suggestion buttons)
│   ├── ChatMessage[] (message history)
│   │   └── QueryResultDisplay (for assistant messages with queries)
│   │       └── QueryChart
│   ├── div.message.streaming (live SSE output)
│   │   ├── div.progress-indicator
│   │   ├── div.thinking-status
│   │   ├── div.streaming-text + cursor
│   │   ├── div.tool-status (executing/success/error)
│   │   └── div.clarification-request (with option buttons)
│   └── div.error-message (on error)
└── ChatInput
```

---

## Visual Design Patterns

**Color Usage**:
- Streaming text: inherits `--text-primary`
- Tool status executing: inherits accent color (spinning animation via `@keyframes spin`)
- Tool status success: green (class-based)
- Tool status error: red (class-based)
- Thinking indicator: pulsing animation via `@keyframes pulse`

**Animations**:
- `spin`: 1s linear infinite (spinner icons)
- `pulse`: opacity animation (thinking indicator)
- Cursor `▋`: CSS blink animation on `.cursor` class

---

## Notes

- `messagesEndRef` div at bottom triggers auto-scroll on both `messages` change and `streamingState.currentText` change
- `useSuggestions` generates contextual suggestions based on table schema and current input value
- `ChatMessage` wrapped in `memo()` to prevent re-renders during streaming updates
