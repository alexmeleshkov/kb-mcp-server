/**
 * Hook for managing query history with localStorage persistence.
 */

import { useState, useEffect, useCallback } from 'react';

const STORAGE_KEY = 'db-chat-query-history';
const MAX_HISTORY_ITEMS = 50;

export interface QueryHistoryItem {
  id: string;
  question: string;
  timestamp: string;
  successful: boolean;
}

interface UseQueryHistoryResult {
  history: QueryHistoryItem[];
  addToHistory: (question: string, successful: boolean) => void;
  removeFromHistory: (id: string) => void;
  clearHistory: () => void;
}

function loadHistory(): QueryHistoryItem[] {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) {
      return JSON.parse(stored);
    }
  } catch (e) {
    console.error('Failed to load query history:', e);
  }
  return [];
}

function saveHistory(history: QueryHistoryItem[]): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(history));
  } catch (e) {
    console.error('Failed to save query history:', e);
  }
}

export function useQueryHistory(): UseQueryHistoryResult {
  const [history, setHistory] = useState<QueryHistoryItem[]>(() => loadHistory());

  // Save to localStorage whenever history changes
  useEffect(() => {
    saveHistory(history);
  }, [history]);

  const addToHistory = useCallback((question: string, successful: boolean) => {
    const trimmed = question.trim();
    if (!trimmed) return;

    setHistory(prev => {
      // Check if this exact question already exists recently
      const existingIndex = prev.findIndex(
        item => item.question.toLowerCase() === trimmed.toLowerCase()
      );

      let newHistory: QueryHistoryItem[];

      if (existingIndex >= 0) {
        // Move existing to top and update timestamp
        const existing = prev[existingIndex];
        newHistory = [
          { ...existing, timestamp: new Date().toISOString(), successful },
          ...prev.slice(0, existingIndex),
          ...prev.slice(existingIndex + 1),
        ];
      } else {
        // Add new item
        const newItem: QueryHistoryItem = {
          id: crypto.randomUUID(),
          question: trimmed,
          timestamp: new Date().toISOString(),
          successful,
        };
        newHistory = [newItem, ...prev];
      }

      // Limit history size
      return newHistory.slice(0, MAX_HISTORY_ITEMS);
    });
  }, []);

  const removeFromHistory = useCallback((id: string) => {
    setHistory(prev => prev.filter(item => item.id !== id));
  }, []);

  const clearHistory = useCallback(() => {
    setHistory([]);
  }, []);

  return {
    history,
    addToHistory,
    removeFromHistory,
    clearHistory,
  };
}
