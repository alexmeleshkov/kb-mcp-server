/**
 * Hook for generating query suggestions based on schema and history.
 */

import { useMemo } from 'react';
import type { TableSchema } from '../types/chat';
import type { QueryHistoryItem } from './useQueryHistory';

export interface Suggestion {
  text: string;
  type: 'template' | 'history' | 'column';
}

// Common question templates (for reference, used in suggestion logic below)
// Templates: 'How many {table} are there?', 'Show me all {table}', etc.

/**
 * Generate suggestions based on schema, history, and current input.
 */
export function useSuggestions(
  tables: TableSchema[],
  history: QueryHistoryItem[],
  input: string
): Suggestion[] {
  return useMemo(() => {
    const suggestions: Suggestion[] = [];
    const inputLower = input.toLowerCase().trim();

    // If input is empty, show general suggestions
    if (!inputLower) {
      // Add some starter suggestions based on tables
      if (tables.length > 0) {
        const table = tables[0];
        suggestions.push(
          { text: `How many ${table.name} are there?`, type: 'template' },
          { text: `Show me all ${table.name}`, type: 'template' },
        );

        // Add a column-based suggestion if available
        const numericCol = table.columns.find(c =>
          c.data_type.toLowerCase().includes('int') ||
          c.data_type.toLowerCase().includes('num') ||
          c.data_type.toLowerCase().includes('decimal')
        );
        if (numericCol) {
          suggestions.push({
            text: `What is the total ${numericCol.name}?`,
            type: 'template',
          });
        }

        const textCol = table.columns.find(c =>
          c.data_type.toLowerCase().includes('varchar') ||
          c.data_type.toLowerCase().includes('text') ||
          c.data_type.toLowerCase().includes('string')
        );
        if (textCol) {
          suggestions.push({
            text: `Count ${table.name} by ${textCol.name}`,
            type: 'template',
          });
        }
      }

      // Add recent history items
      history.slice(0, 3).forEach(item => {
        if (!suggestions.some(s => s.text.toLowerCase() === item.question.toLowerCase())) {
          suggestions.push({ text: item.question, type: 'history' });
        }
      });

      return suggestions.slice(0, 6);
    }

    // Filter history items that match input
    history.forEach(item => {
      if (
        item.question.toLowerCase().includes(inputLower) &&
        item.question.toLowerCase() !== inputLower
      ) {
        suggestions.push({ text: item.question, type: 'history' });
      }
    });

    // Generate template-based suggestions
    tables.forEach(table => {
      const tableLower = table.name.toLowerCase();

      // If typing table name, suggest queries about it
      if (tableLower.includes(inputLower) || inputLower.includes(tableLower)) {
        if (!suggestions.some(s => s.text.toLowerCase().includes(`how many ${tableLower}`))) {
          suggestions.push({
            text: `How many ${table.name} are there?`,
            type: 'template',
          });
        }
        if (!suggestions.some(s => s.text.toLowerCase().includes(`show me all ${tableLower}`))) {
          suggestions.push({
            text: `Show me all ${table.name}`,
            type: 'template',
          });
        }
      }

      // Check columns
      table.columns.forEach(col => {
        const colLower = col.name.toLowerCase();
        if (colLower.includes(inputLower) || inputLower.includes(colLower)) {
          suggestions.push({
            text: `Show ${table.name} by ${col.name}`,
            type: 'column',
          });
          suggestions.push({
            text: `What are the unique ${col.name} values?`,
            type: 'column',
          });
        }
      });
    });

    // Common patterns based on keywords in input
    if (inputLower.includes('how many') && !inputLower.includes('?')) {
      tables.forEach(table => {
        suggestions.push({
          text: `How many ${table.name} are there?`,
          type: 'template',
        });
      });
    }

    if (inputLower.includes('show') || inputLower.includes('list')) {
      tables.forEach(table => {
        if (!suggestions.some(s => s.text.toLowerCase().includes(table.name.toLowerCase()))) {
          suggestions.push({
            text: `Show me all ${table.name}`,
            type: 'template',
          });
        }
      });
    }

    if (inputLower.includes('top') || inputLower.includes('best') || inputLower.includes('most')) {
      tables.forEach(table => {
        suggestions.push({
          text: `What are the top 10 ${table.name}?`,
          type: 'template',
        });
      });
    }

    if (inputLower.includes('count') || inputLower.includes('group')) {
      tables.forEach(table => {
        const textCol = table.columns.find(c =>
          c.data_type.toLowerCase().includes('varchar') ||
          c.data_type.toLowerCase().includes('text')
        );
        if (textCol) {
          suggestions.push({
            text: `Count ${table.name} by ${textCol.name}`,
            type: 'template',
          });
        }
      });
    }

    // Remove duplicates and limit
    const unique = suggestions.filter(
      (s, i, arr) => arr.findIndex(x => x.text.toLowerCase() === s.text.toLowerCase()) === i
    );

    return unique.slice(0, 6);
  }, [tables, history, input]);
}
