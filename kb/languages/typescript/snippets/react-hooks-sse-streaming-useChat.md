# React SSE Streaming State Machine with AbortController (useChat)

**Language**: typescript
**Technology**: react-hooks
**Feature**: sse-streaming
**Source project**: db-chat-nl-master
**Key files**: frontend/src/hooks/useChat.ts, frontend/src/services/api.ts

---

## Overview

A React hook that manages the complete lifecycle of a streaming chat interaction: sending
a message, consuming Server-Sent Events, tracking 9 distinct event types through a typed
state machine, running an elapsed-time timer, supporting mid-stream cancellation via
`AbortController`, handling the clarification flow (where the LLM asks a follow-up
question), and preserving partial content on error.

This pattern applies to any React application that streams LLM output via SSE and needs
richer feedback than a simple loading spinner — for example showing "thinking...",
"generating SQL...", "executing query..." progress stages as the model works.

## Code

```typescript
// frontend/src/hooks/useChat.ts

import { useState, useCallback, useRef, useEffect } from 'react';
import type { ChatMessage } from '../types/chat';
import { sendMessageStreaming, StreamEvent, getConversation } from '../services/api';

type ProgressStage =
  | 'connecting'
  | 'thinking'
  | 'generating_sql'
  | 'executing_query'
  | 'processing_results';

interface ClarificationRequest {
  question: string;
  options: string[];
  context?: string;
}

interface StreamingState {
  isStreaming: boolean;
  currentText: string;
  currentQuery: string | null;
  queryStatus: 'idle' | 'executing' | 'success' | 'error';
  isThinking: boolean;
  thinkingText: string;
  elapsedMs: number;
  progressStage: ProgressStage;
  clarification: ClarificationRequest | null;
}

export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [streamingState, setStreamingState] = useState<StreamingState>({
    isStreaming: false,
    currentText: '',
    currentQuery: null,
    queryStatus: 'idle',
    isThinking: false,
    thinkingText: '',
    elapsedMs: 0,
    progressStage: 'connecting',
    clarification: null,
  });

  const abortControllerRef = useRef<AbortController | null>(null);
  const startTimeRef = useRef<number | null>(null);
  const timerRef = useRef<number | null>(null);

  // Elapsed-time counter — runs only while isStreaming is true
  useEffect(() => {
    if (streamingState.isStreaming && startTimeRef.current) {
      timerRef.current = window.setInterval(() => {
        const elapsed = Date.now() - (startTimeRef.current || Date.now());
        setStreamingState(prev => ({ ...prev, elapsedMs: elapsed }));
      }, 100);
    } else {
      if (timerRef.current) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
    }
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [streamingState.isStreaming]);

  const cancelStream = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
  }, []);

  const sendUserMessage = useCallback(async (content: string) => {
    if (!content.trim()) return;
    cancelStream();

    // Optimistic user message
    setMessages(prev => [...prev, {
      id: crypto.randomUUID(),
      role: 'user',
      content: content.trim(),
      timestamp: new Date().toISOString(),
    }]);
    setIsLoading(true);
    setError(null);

    abortControllerRef.current = new AbortController();
    startTimeRef.current = Date.now();
    setStreamingState({
      isStreaming: true, currentText: '', currentQuery: null,
      queryStatus: 'idle', isThinking: false, thinkingText: '',
      elapsedMs: 0, progressStage: 'connecting', clarification: null,
    });

    let fullText = '';
    const executedQueries: Array<{
      query: string; success: boolean;
      rows?: number; error?: string;
      columns?: string[]; data?: unknown[][];
    }> = [];
    const currentConversationId = conversationId;

    try {
      await sendMessageStreaming(
        content.trim(),
        (event: StreamEvent) => {
          switch (event.type) {
            case 'thinking_start':
              setStreamingState(prev => ({
                ...prev, isThinking: true, thinkingText: '', progressStage: 'thinking',
              }));
              break;

            case 'thinking':
              setStreamingState(prev => ({
                ...prev, thinkingText: prev.thinkingText + (event.content || ''),
              }));
              break;

            case 'thinking_end':
              setStreamingState(prev => ({
                ...prev, isThinking: false, progressStage: 'generating_sql',
              }));
              break;

            case 'text':
              fullText += event.content;
              setStreamingState(prev => ({
                ...prev, currentText: fullText,
                isThinking: false, progressStage: 'processing_results',
              }));
              break;

            case 'tool_start':
              setStreamingState(prev => ({
                ...prev, currentQuery: event.query,
                queryStatus: 'executing', progressStage: 'executing_query',
              }));
              break;

            case 'tool_result':
              executedQueries.push({
                query: event.query, success: event.success,
                rows: event.rows, error: event.error,
                columns: event.columns, data: event.data,
              });
              setStreamingState(prev => ({
                ...prev,
                queryStatus: event.success ? 'success' : 'error',
                progressStage: event.success ? 'processing_results' : 'generating_sql',
              }));
              break;

            case 'error':
              setError(event.message);
              break;

            case 'done':
              if (event.conversation_id) setConversationId(event.conversation_id);
              setMessages(prev => [...prev, {
                id: crypto.randomUUID(),
                role: 'assistant',
                content: fullText,
                timestamp: new Date().toISOString(),
                executedQueries: executedQueries.length > 0 ? executedQueries : undefined,
              }]);
              startTimeRef.current = null;
              setStreamingState({
                isStreaming: false, currentText: '', currentQuery: null,
                queryStatus: 'idle', isThinking: false, thinkingText: '',
                elapsedMs: 0, progressStage: 'connecting', clarification: null,
              });
              break;

            case 'heartbeat':
              break; // Keep-alive — no UI update needed

            case 'clarification_needed':
              setStreamingState(prev => ({
                ...prev,
                clarification: {
                  question: event.question || '',
                  options: event.options || [],
                  context: event.context,
                },
                progressStage: 'processing_results',
              }));
              break;

            case 'waiting_for_clarification':
              startTimeRef.current = null;
              setStreamingState(prev => ({ ...prev, isStreaming: false }));
              setIsLoading(false);
              break;
          }
        },
        abortControllerRef.current.signal,
        currentConversationId
      );
    } catch (err) {
      startTimeRef.current = null;
      if ((err as Error).name === 'AbortError') {
        // User cancelled — reset silently
        setStreamingState({
          isStreaming: false, currentText: '', currentQuery: null,
          queryStatus: 'idle', isThinking: false, thinkingText: '',
          elapsedMs: 0, progressStage: 'connecting', clarification: null,
        });
      } else {
        let errorMessage = err instanceof Error ? err.message : 'Failed to send message';
        if (errorMessage.includes('timed out') || errorMessage.includes('timeout')) {
          errorMessage = 'This question needs a lot of data processing. '
            + 'Try being more specific, like "Show top 10..." or "How many... in 2024?"';
        } else if (errorMessage.includes('network') || errorMessage.includes('fetch')) {
          errorMessage = 'Connection was interrupted. Please try again.';
        }
        setError(errorMessage);
        // Preserve partial content rather than discarding it
        if (fullText) {
          setMessages(prev => [...prev, {
            id: crypto.randomUUID(),
            role: 'assistant',
            content: fullText + `\n\n*Error: ${errorMessage}*`,
            timestamp: new Date().toISOString(),
          }]);
        }
        setStreamingState({
          isStreaming: false, currentText: '', currentQuery: null,
          queryStatus: 'idle', isThinking: false, thinkingText: '',
          elapsedMs: 0, progressStage: 'connecting', clarification: null,
        });
      }
    } finally {
      setIsLoading(false);
      abortControllerRef.current = null;
    }
  }, [cancelStream, conversationId]);

  const selectClarificationOption = useCallback((option: string) => {
    setStreamingState(prev => ({ ...prev, clarification: null }));
    sendUserMessage(option);
  }, [sendUserMessage]);

  const loadConversation = useCallback(async (id: string) => {
    cancelStream();
    setIsLoading(true);
    try {
      const conversation = await getConversation(id);
      setConversationId(id);
      setMessages(conversation.messages.map(msg => ({
        id: msg.id,
        role: msg.role as 'user' | 'assistant',
        content: msg.content,
        timestamp: msg.created_at,
      })));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load conversation');
    } finally {
      setIsLoading(false);
    }
  }, [cancelStream]);

  return {
    messages, isLoading, error, conversationId, streamingState,
    sendUserMessage, clearChat: useCallback(() => {
      cancelStream();
      startTimeRef.current = null;
      setMessages([]);
      setConversationId(null);
      setError(null);
      setStreamingState({
        isStreaming: false, currentText: '', currentQuery: null,
        queryStatus: 'idle', isThinking: false, thinkingText: '',
        elapsedMs: 0, progressStage: 'connecting', clarification: null,
      });
    }, [cancelStream]),
    cancelStream, loadConversation,
    clearError: useCallback(() => setError(null), []),
    selectClarificationOption,
  };
}
```

## How It Works

1. **Typed state machine**: `StreamingState` holds the full UI state. Each SSE event
   type transitions specific fields. `progressStage` advances through
   `connecting → thinking → generating_sql → executing_query → processing_results` as
   events arrive, driving the progress indicator in the UI.

2. **Elapsed-time timer**: A `useEffect` starts a 100ms `setInterval` when
   `isStreaming` becomes `true` and clears it when `isStreaming` becomes `false`.
   `startTimeRef` holds the start timestamp (a `useRef` so updates do not trigger
   re-renders).

3. **AbortController cancellation**: Each call to `sendUserMessage` creates a fresh
   `AbortController` and stores it in `abortControllerRef`. `cancelStream()` calls
   `.abort()` on it, which causes `fetch()` inside `sendMessageStreaming` to throw an
   `AbortError`. The catch block detects this and resets state silently.

4. **Clarification flow**: When `clarification_needed` arrives, the question and options
   are placed in `streamingState.clarification`. The UI renders clickable options.
   `selectClarificationOption(option)` clears the clarification state and calls
   `sendUserMessage(option)` — the selected option becomes the next user message.

5. **Partial-content preservation**: If an error occurs mid-stream, `fullText` may
   already contain several paragraphs of the LLM's response. Rather than discarding
   them, the catch block appends them to `messages` with the error appended inline.

6. **Heartbeat no-op**: `case 'heartbeat': break` — the 15-second heartbeat events from
   the backend keep the SSE connection alive but require no UI state change.

## Usage

```tsx
// frontend/src/components/ChatContainer.tsx

import { useChat } from '../hooks/useChat';

export function ChatContainer() {
  const {
    messages, isLoading, error, streamingState,
    sendUserMessage, clearChat, cancelStream,
    selectClarificationOption,
  } = useChat();

  return (
    <div>
      {streamingState.isStreaming && (
        <div>
          {streamingState.progressStage} — {(streamingState.elapsedMs / 1000).toFixed(1)}s
          <button onClick={cancelStream}>Cancel</button>
        </div>
      )}
      {streamingState.clarification && (
        <div>
          <p>{streamingState.clarification.question}</p>
          {streamingState.clarification.options.map(opt => (
            <button key={opt} onClick={() => selectClarificationOption(opt)}>{opt}</button>
          ))}
        </div>
      )}
      <input onKeyDown={e => {
        if (e.key === 'Enter') sendUserMessage(e.currentTarget.value);
      }} />
    </div>
  );
}
```

## Related

- Technology: [[react-hooks]]
- Technology: [[sse]]
- Technology: [[typescript]]
- Feature: [[sse-streaming]]
- Feature: [[chat-interface]]
- Project: [[db-chat-nl-master]]
