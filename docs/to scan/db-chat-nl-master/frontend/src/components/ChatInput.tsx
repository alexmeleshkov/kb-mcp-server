/**
 * Component for the chat input field with suggestions.
 */

import { useState, useCallback, useRef, useEffect, KeyboardEvent, FormEvent } from 'react';
import type { Suggestion } from '../hooks/useSuggestions';

interface ChatInputProps {
  onSend: (message: string) => void;
  disabled?: boolean;
  placeholder?: string;
  suggestions?: Suggestion[];
  onInputChange?: (value: string) => void;
}

export function ChatInput({
  onSend,
  disabled = false,
  placeholder = 'Ask a question about your data...',
  suggestions = [],
  onInputChange,
}: ChatInputProps) {
  const [value, setValue] = useState('');
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [selectedIndex, setSelectedIndex] = useState(-1);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const suggestionsRef = useRef<HTMLDivElement>(null);

  // Notify parent of input changes for suggestion generation
  useEffect(() => {
    onInputChange?.(value);
  }, [value, onInputChange]);

  // Reset selection when suggestions change
  useEffect(() => {
    setSelectedIndex(-1);
  }, [suggestions]);

  const handleSubmit = useCallback(
    (e: FormEvent) => {
      e.preventDefault();
      if (value.trim() && !disabled) {
        onSend(value.trim());
        setValue('');
        setShowSuggestions(false);
      }
    },
    [value, disabled, onSend]
  );

  const handleSelectSuggestion = useCallback(
    (suggestion: Suggestion) => {
      setValue(suggestion.text);
      setShowSuggestions(false);
      inputRef.current?.focus();
    },
    []
  );

  const handleKeyDown = useCallback(
    (e: KeyboardEvent<HTMLTextAreaElement>) => {
      // Handle suggestion navigation
      if (showSuggestions && suggestions.length > 0) {
        if (e.key === 'ArrowDown') {
          e.preventDefault();
          setSelectedIndex(prev =>
            prev < suggestions.length - 1 ? prev + 1 : prev
          );
          return;
        }
        if (e.key === 'ArrowUp') {
          e.preventDefault();
          setSelectedIndex(prev => (prev > 0 ? prev - 1 : -1));
          return;
        }
        if (e.key === 'Tab' || (e.key === 'Enter' && selectedIndex >= 0)) {
          e.preventDefault();
          if (selectedIndex >= 0 && selectedIndex < suggestions.length) {
            handleSelectSuggestion(suggestions[selectedIndex]);
          } else if (suggestions.length > 0) {
            handleSelectSuggestion(suggestions[0]);
          }
          return;
        }
        if (e.key === 'Escape') {
          setShowSuggestions(false);
          return;
        }
      }

      // Regular Enter to send
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        if (value.trim() && !disabled) {
          onSend(value.trim());
          setValue('');
          setShowSuggestions(false);
        }
      }
    },
    [value, disabled, onSend, showSuggestions, suggestions, selectedIndex, handleSelectSuggestion]
  );

  const handleFocus = useCallback(() => {
    if (suggestions.length > 0) {
      setShowSuggestions(true);
    }
  }, [suggestions.length]);

  const handleBlur = useCallback(() => {
    // Delay hiding to allow clicking on suggestions
    setTimeout(() => {
      if (!suggestionsRef.current?.contains(document.activeElement)) {
        setShowSuggestions(false);
      }
    }, 150);
  }, []);

  // Show suggestions when there are any and input is focused
  useEffect(() => {
    if (suggestions.length > 0 && document.activeElement === inputRef.current) {
      setShowSuggestions(true);
    }
  }, [suggestions]);

  return (
    <div className="chat-input-wrapper">
      {showSuggestions && suggestions.length > 0 && (
        <div className="suggestions-dropdown" ref={suggestionsRef}>
          {suggestions.map((suggestion, index) => (
            <button
              key={`${suggestion.type}-${index}`}
              className={`suggestion-item ${selectedIndex === index ? 'selected' : ''} ${suggestion.type}`}
              onClick={() => handleSelectSuggestion(suggestion)}
              type="button"
            >
              <span className="suggestion-icon">
                {suggestion.type === 'history' && (
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <circle cx="12" cy="12" r="10" />
                    <polyline points="12,6 12,12 16,14" />
                  </svg>
                )}
                {suggestion.type === 'template' && (
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M12 2L2 7l10 5 10-5-10-5z" />
                    <path d="M2 17l10 5 10-5" />
                    <path d="M2 12l10 5 10-5" />
                  </svg>
                )}
                {suggestion.type === 'column' && (
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <rect x="3" y="3" width="18" height="18" rx="2" />
                    <path d="M3 9h18" />
                    <path d="M9 21V9" />
                  </svg>
                )}
              </span>
              <span className="suggestion-text">{suggestion.text}</span>
              <span className="suggestion-hint">
                {suggestion.type === 'history' ? 'Recent' : suggestion.type === 'template' ? 'Suggested' : 'Column'}
              </span>
            </button>
          ))}
        </div>
      )}

      <form className="chat-input-form" onSubmit={handleSubmit}>
        <textarea
          ref={inputRef}
          className="chat-input"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={handleKeyDown}
          onFocus={handleFocus}
          onBlur={handleBlur}
          placeholder={placeholder}
          disabled={disabled}
          rows={2}
        />
        <button
          type="submit"
          className="send-button"
          disabled={disabled || !value.trim()}
        >
          {disabled ? 'Processing...' : 'Send'}
        </button>
      </form>
    </div>
  );
}
