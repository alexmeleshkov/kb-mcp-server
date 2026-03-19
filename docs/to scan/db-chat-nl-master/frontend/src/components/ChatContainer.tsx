/**
 * Main chat container component with streaming support.
 */

import { useEffect, useRef, useCallback, useState } from 'react';
import { ChatMessage } from './ChatMessage';
import { ChatInput } from './ChatInput';
import { useChat } from '../hooks/useChat';
import { useSuggestions } from '../hooks/useSuggestions';
import type { TableSchema } from '../types/chat';

interface ChatContainerProps {
  onClearChat?: () => void;
  tables?: TableSchema[];
  conversationId?: string | null;
}

// Format elapsed time
function formatElapsed(ms: number): string {
  if (ms < 1000) return '';
  const seconds = Math.floor(ms / 1000);
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;
  return `${minutes}m ${remainingSeconds}s`;
}

// Get progress message based on stage and elapsed time
function getProgressMessage(stage: string, elapsedMs: number): string {
  const seconds = Math.floor(elapsedMs / 1000);

  // Time-based messages (override stage-based for better UX)
  if (seconds >= 20) {
    return `This query is complex, still working... (${seconds}s)`;
  }
  if (seconds >= 15) {
    return `Taking longer than usual, almost there... (${seconds}s)`;
  }
  if (seconds >= 10) {
    return `Processing large dataset... (${seconds}s)`;
  }
  if (seconds >= 5) {
    return `Analyzing data... (${seconds}s)`;
  }

  // Stage-based messages for early phase
  switch (stage) {
    case 'connecting':
      return 'Connecting...';
    case 'thinking':
      return 'Analyzing your question...';
    case 'generating_sql':
      return 'Generating query...';
    case 'executing_query':
      return seconds > 0 ? `Executing query... (${seconds}s)` : 'Executing query...';
    case 'processing_results':
      return 'Processing results...';
    default:
      return 'Processing...';
  }
}

export function ChatContainer({
  onClearChat,
  tables = [],
  conversationId,
}: ChatContainerProps) {
  const { messages, isLoading, error, streamingState, sendUserMessage, clearChat, cancelStream, loadConversation, clearError, selectClarificationOption } = useChat();
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [inputValue, setInputValue] = useState('');

  // Generate suggestions based on tables and current input
  const suggestions = useSuggestions(tables, [], inputValue);

  // Auto-scroll to bottom when new messages arrive or streaming updates
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingState.currentText]);

  // Load conversation when conversationId changes
  useEffect(() => {
    if (conversationId) {
      loadConversation(conversationId);
    }
  }, [conversationId, loadConversation]);

  // Send message handler
  const handleSendMessage = useCallback(async (content: string) => {
    await sendUserMessage(content);
  }, [sendUserMessage]);

  // Clear chat handler
  void clearChat;
  void onClearChat;

  return (
    <div className="chat-container">
      <div className="chat-messages">
        {messages.length === 0 && !streamingState.isStreaming ? (
          <div className="empty-state">
            <div className="empty-state-icon">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"
                />
              </svg>
            </div>
            <h2>Welcome to Fan Data Insights</h2>
            <p>
              Ask questions about your data in natural language.
              Claude will analyze and query the database for you.
            </p>

            {/* Clickable suggestion chips */}
            {tables.length > 0 && (
              <div className="welcome-chips">
                <button
                  className="welcome-chip"
                  onClick={() => handleSendMessage(`How many ${tables[0].name} are there?`)}
                >
                  <span className="welcome-chip-icon">📊</span>
                  Count {tables[0].name}
                </button>
                <button
                  className="welcome-chip"
                  onClick={() => handleSendMessage(`Show me all ${tables[0].name}`)}
                >
                  <span className="welcome-chip-icon">📋</span>
                  View {tables[0].name}
                </button>
                {tables[0].columns.length > 0 && (
                  <button
                    className="welcome-chip"
                    onClick={() => handleSendMessage(`What are the unique ${tables[0].columns[0].name} values?`)}
                  >
                    <span className="welcome-chip-icon">🔍</span>
                    Explore {tables[0].columns[0].name}
                  </button>
                )}
                {tables.length > 1 && (
                  <button
                    className="welcome-chip"
                    onClick={() => handleSendMessage(`What tables are available?`)}
                  >
                    <span className="welcome-chip-icon">🗃️</span>
                    List tables
                  </button>
                )}
              </div>
            )}

            {tables.length === 0 && (
              <div className="example-questions">
                <p className="example-label">Upload a database to get started:</p>
                <p className="hint">Use the Schema tab in the sidebar to upload JSON files</p>
              </div>
            )}
          </div>
        ) : (
          <>
            {messages.map((message) => (
              <ChatMessage key={message.id} message={message} />
            ))}
          </>
        )}

        {/* Streaming response */}
        {streamingState.isStreaming && (
          <div className="message assistant streaming">
            <div className="message-content">
              {/* Progress indicator with elapsed time */}
              {!streamingState.currentText && (
                <div className="progress-indicator">
                  <span className="progress-spinner">
                    <svg className="spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M12 2v4m0 12v4m-8-10h4m12 0h4m-5.66-5.66l-2.83 2.83m-5.02 5.02l-2.83 2.83m11.31 0l-2.83-2.83m-5.02-5.02l-2.83-2.83"/>
                    </svg>
                  </span>
                  <span className="progress-text">
                    {getProgressMessage(streamingState.progressStage, streamingState.elapsedMs)}
                  </span>
                  {/* Show action buttons after 15 seconds */}
                  {streamingState.elapsedMs > 15000 && (
                    <button className="simplify-button" onClick={cancelStream} title="Try a simpler question">
                      Try simpler question
                    </button>
                  )}
                </div>
              )}

              {/* Extended Thinking indicator */}
              {streamingState.isThinking && (
                <div className="thinking-status">
                  <span className="thinking-icon">
                    <svg className="pulse" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <circle cx="12" cy="12" r="10" />
                      <path d="M12 6v6l4 2" />
                    </svg>
                  </span>
                  <span className="thinking-label">Thinking deeply...</span>
                  {streamingState.thinkingText && (
                    <span className="thinking-preview">
                      {streamingState.thinkingText.slice(-100)}
                    </span>
                  )}
                </div>
              )}

              {streamingState.currentText && (
                <div className="streaming-text">
                  {streamingState.currentText}
                  <span className="cursor">▋</span>
                </div>
              )}

              {streamingState.queryStatus === 'executing' && streamingState.currentQuery && (
                <div className="tool-status executing">
                  <span className="tool-icon">
                    <svg className="spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M12 2v4m0 12v4m-8-10h4m12 0h4m-5.66-5.66l-2.83 2.83m-5.02 5.02l-2.83 2.83m11.31 0l-2.83-2.83m-5.02-5.02l-2.83-2.83"/>
                    </svg>
                  </span>
                  <span className="tool-label">
                    {streamingState.elapsedMs > 10000
                      ? 'Processing large dataset...'
                      : 'Executing SQL query...'}
                    {streamingState.elapsedMs > 3000 && (
                      <span className="elapsed-time"> ({formatElapsed(streamingState.elapsedMs)})</span>
                    )}
                  </span>
                </div>
              )}

              {streamingState.queryStatus === 'success' && (
                <div className="tool-status success">
                  <span className="tool-icon">✓</span>
                  <span className="tool-label">Query executed successfully</span>
                </div>
              )}

              {streamingState.queryStatus === 'error' && (
                <div className="tool-status error">
                  <span className="tool-icon">✗</span>
                  <span className="tool-label">Query failed, retrying...</span>
                </div>
              )}

              {/* Clarification request */}
              {streamingState.clarification && (
                <div className="clarification-request">
                  <div className="clarification-question">
                    <span className="clarification-icon">❓</span>
                    {streamingState.clarification.question}
                  </div>
                  {streamingState.clarification.context && (
                    <div className="clarification-context">
                      {streamingState.clarification.context}
                    </div>
                  )}
                  <div className="clarification-options">
                    {streamingState.clarification.options.map((option, index) => (
                      <button
                        key={index}
                        className="clarification-option"
                        onClick={() => selectClarificationOption(option)}
                      >
                        {option}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Clarification UI (when not streaming but waiting for response) */}
        {!streamingState.isStreaming && streamingState.clarification && (
          <div className="message assistant">
            <div className="message-content">
              <div className="clarification-request">
                <div className="clarification-question">
                  <span className="clarification-icon">❓</span>
                  {streamingState.clarification.question}
                </div>
                {streamingState.clarification.context && (
                  <div className="clarification-context">
                    {streamingState.clarification.context}
                  </div>
                )}
                <div className="clarification-options">
                  {streamingState.clarification.options.map((option, index) => (
                    <button
                      key={index}
                      className="clarification-option"
                      onClick={() => selectClarificationOption(option)}
                    >
                      {option}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Loading indicator (fallback) */}
        {isLoading && !streamingState.isStreaming && (
          <div className="loading-indicator">
            <span className="loading-spinner" />
            <span>Connecting...</span>
          </div>
        )}

        {error && !isLoading && !streamingState.isStreaming && (
          <div className="error-message">
            <div className="error-content">
              <span className="error-icon">⚠</span>
              <span className="error-text">{error}</span>
            </div>
            <button
              className="retry-button"
              onClick={() => {
                clearError();
                // Get the last user message and retry
                const lastUserMsg = [...messages].reverse().find(m => m.role === 'user');
                if (lastUserMsg) {
                  handleSendMessage(lastUserMsg.content);
                }
              }}
            >
              Try Again
            </button>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      <ChatInput
        onSend={handleSendMessage}
        disabled={isLoading}
        suggestions={suggestions}
        onInputChange={setInputValue}
      />
    </div>
  );
}
