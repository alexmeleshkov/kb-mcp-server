/**
 * Custom hook for managing chat state with streaming support.
 */

import { useState, useCallback, useRef, useEffect } from 'react';
import type { ChatMessage } from '../types/chat';
import { sendMessageStreaming, StreamEvent, getConversation } from '../services/api';

type ProgressStage = 'connecting' | 'thinking' | 'generating_sql' | 'executing_query' | 'processing_results';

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

interface UseChatResult {
  messages: ChatMessage[];
  isLoading: boolean;
  error: string | null;
  conversationId: string | null;
  streamingState: StreamingState;
  sendUserMessage: (content: string) => Promise<void>;
  clearChat: () => void;
  cancelStream: () => void;
  loadConversation: (id: string) => Promise<void>;
  clearError: () => void;
  selectClarificationOption: (option: string) => void;
}

export function useChat(): UseChatResult {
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

  // Elapsed time timer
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
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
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

    // Cancel any existing stream
    cancelStream();

    // Add user message immediately
    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      content: content.trim(),
      timestamp: new Date().toISOString(),
    };

    setMessages(prev => [...prev, userMessage]);
    setIsLoading(true);
    setError(null);

    // Create new abort controller
    abortControllerRef.current = new AbortController();

    // Initialize streaming state and timer
    startTimeRef.current = Date.now();
    setStreamingState({
      isStreaming: true,
      currentText: '',
      currentQuery: null,
      queryStatus: 'idle',
      isThinking: false,
      thinkingText: '',
      elapsedMs: 0,
      progressStage: 'connecting',
      clarification: null,
    });

    // Collect the full response
    let fullText = '';
    const executedQueries: Array<{
      query: string;
      success: boolean;
      rows?: number;
      error?: string;
      columns?: string[];
      data?: unknown[][];
    }> = [];

    // Capture current conversationId for the closure
    const currentConversationId = conversationId;

    try {
      await sendMessageStreaming(
        content.trim(),
        (event: StreamEvent) => {
          switch (event.type) {
            case 'thinking_start':
              setStreamingState(prev => ({
                ...prev,
                isThinking: true,
                thinkingText: '',
                progressStage: 'thinking',
              }));
              break;

            case 'thinking':
              setStreamingState(prev => ({
                ...prev,
                thinkingText: prev.thinkingText + (event.content || ''),
              }));
              break;

            case 'thinking_end':
              setStreamingState(prev => ({
                ...prev,
                isThinking: false,
                progressStage: 'generating_sql',
              }));
              break;

            case 'text':
              fullText += event.content;
              setStreamingState(prev => ({
                ...prev,
                currentText: fullText,
                isThinking: false,
                progressStage: 'processing_results',
              }));
              break;

            case 'tool_start':
              setStreamingState(prev => ({
                ...prev,
                currentQuery: event.query,
                queryStatus: 'executing',
                progressStage: 'executing_query',
              }));
              break;

            case 'tool_result':
              executedQueries.push({
                query: event.query,
                success: event.success,
                rows: event.rows,
                error: event.error,
                columns: event.columns,
                data: event.data,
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
              // Store conversation_id for memory
              if (event.conversation_id) {
                setConversationId(event.conversation_id);
              }

              // Build final message - text only, queries stored separately
              const assistantMessage: ChatMessage = {
                id: crypto.randomUUID(),
                role: 'assistant',
                content: fullText,
                timestamp: new Date().toISOString(),
                executedQueries: executedQueries.length > 0 ? executedQueries : undefined,
              };

              setMessages(prev => [...prev, assistantMessage]);
              startTimeRef.current = null;
              setStreamingState({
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
              break;

            case 'heartbeat':
              // Keep-alive event - ignore
              break;

            case 'clarification_needed':
              // AI is asking for clarification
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
              // Stop streaming, keep clarification visible
              startTimeRef.current = null;
              setStreamingState(prev => ({
                ...prev,
                isStreaming: false,
              }));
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
        // Stream was cancelled
        setStreamingState({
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
      } else {
        // Provide user-friendly error messages
        let errorMessage = err instanceof Error ? err.message : 'Failed to send message';

        // Map common errors to friendly messages
        if (errorMessage.includes('timed out') || errorMessage.includes('timeout')) {
          errorMessage = 'This question needs a lot of data processing. Try being more specific, like "Show top 10..." or "How many... in 2024?"';
        } else if (errorMessage.includes('network') || errorMessage.includes('fetch')) {
          errorMessage = 'Connection was interrupted. This can happen with complex queries. Please try again.';
        } else if (errorMessage.includes('Stream request failed')) {
          errorMessage = 'Having trouble connecting. Please try again in a moment.';
        }

        setError(errorMessage);

        // Add error message if we have partial content
        if (fullText) {
          const partialMessage: ChatMessage = {
            id: crypto.randomUUID(),
            role: 'assistant',
            content: fullText + `\n\n*Error: ${errorMessage}*`,
            timestamp: new Date().toISOString(),
          };
          setMessages(prev => [...prev, partialMessage]);
        }

        setStreamingState({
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
      }
    } finally {
      setIsLoading(false);
      abortControllerRef.current = null;
    }
  }, [cancelStream, conversationId]);

  const clearChat = useCallback(() => {
    cancelStream();
    startTimeRef.current = null;
    setMessages([]);
    setConversationId(null);
    setError(null);
    setStreamingState({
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
  }, [cancelStream]);

  // Handle user selecting a clarification option
  const selectClarificationOption = useCallback((option: string) => {
    // Clear clarification state
    setStreamingState(prev => ({
      ...prev,
      clarification: null,
    }));
    // Send the selected option as a user message
    sendUserMessage(option);
  }, [sendUserMessage]);

  const loadConversation = useCallback(async (id: string) => {
    cancelStream();
    setIsLoading(true);
    setError(null);

    try {
      const conversation = await getConversation(id);
      setConversationId(id);

      // Convert conversation messages to chat messages
      const chatMessages: ChatMessage[] = conversation.messages.map(msg => ({
        id: msg.id,
        role: msg.role as 'user' | 'assistant',
        content: msg.content,
        timestamp: msg.created_at,
      }));

      setMessages(chatMessages);
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to load conversation';
      setError(errorMessage);
    } finally {
      setIsLoading(false);
    }
  }, [cancelStream]);

  const clearError = useCallback(() => {
    setError(null);
  }, []);

  return {
    messages,
    isLoading,
    error,
    conversationId,
    streamingState,
    sendUserMessage,
    clearChat,
    cancelStream,
    loadConversation,
    clearError,
    selectClarificationOption,
  };
}
