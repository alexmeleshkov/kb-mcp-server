/**
 * Component for rendering a single chat message.
 */

import { memo, useCallback } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { ChatMessage as ChatMessageType, ExecutedQuery } from '../types/chat';
import { QueryChart } from './QueryChart';

interface ChatMessageProps {
  message: ChatMessageType;
}

/**
 * Convert query results to CSV string.
 */
function toCSV(columns: string[], data: unknown[][]): string {
  const escapeCell = (cell: unknown): string => {
    if (cell === null || cell === undefined) return '';
    const str = String(cell);
    if (str.includes(',') || str.includes('"') || str.includes('\n')) {
      return `"${str.replace(/"/g, '""')}"`;
    }
    return str;
  };

  const headerRow = columns.map(escapeCell).join(',');
  const dataRows = data.map(row => row.map(escapeCell).join(','));
  return [headerRow, ...dataRows].join('\n');
}

/**
 * Trigger CSV file download.
 */
function downloadCSV(filename: string, csvContent: string): void {
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

/**
 * Component for displaying query results with table and export.
 */
function QueryResultDisplay({ query, index }: { query: ExecutedQuery; index: number }) {
  const handleDownload = useCallback(() => {
    if (query.columns && query.data) {
      const csv = toCSV(query.columns, query.data);
      const timestamp = new Date().toISOString().slice(0, 19).replace(/[:-]/g, '');
      downloadCSV(`query_result_${timestamp}.csv`, csv);
    }
  }, [query.columns, query.data]);

  return (
    <div className="query-result">
      <div className="query-header">
        <span className="query-label">SQL Query {index > 0 ? `#${index + 1}` : ''}</span>
        {query.success && query.columns && query.data && (
          <button className="csv-download-btn" onClick={handleDownload} title="Download as CSV">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="7,10 12,15 17,10" />
              <line x1="12" y1="15" x2="12" y2="3" />
            </svg>
            CSV
          </button>
        )}
      </div>
      <pre className="sql-code"><code>{query.query}</code></pre>

      {query.success ? (
        <>
          <div className="query-stats">
            {query.rows} rows returned
          </div>
          {query.columns && query.data && query.data.length > 0 && (
            <div className="query-table-wrapper">
              <table className="query-table">
                <thead>
                  <tr>
                    {query.columns.map((col, i) => (
                      <th key={i}>{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {query.data.map((row, rowIndex) => (
                    <tr key={rowIndex}>
                      {row.map((cell, cellIndex) => (
                        <td key={cellIndex}>
                          {cell === null ? <span className="null-value">NULL</span> : String(cell)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              {query.rows && query.rows > query.data.length && (
                <div className="table-truncated">
                  Showing {query.data.length} of {query.rows} rows
                </div>
              )}
            </div>
          )}
          {/* Chart visualization */}
          <QueryChart query={query} />
        </>
      ) : (
        <div className="query-error">Error: {query.error}</div>
      )}
    </div>
  );
}

export const ChatMessage = memo(function ChatMessage({ message }: ChatMessageProps) {
  const isUser = message.role === 'user';

  return (
    <div className={`chat-message ${isUser ? 'user' : 'assistant'}`}>
      <div className="message-header">
        <span className="message-role">{isUser ? 'You' : 'Assistant'}</span>
        <span className="message-time">
          {new Date(message.timestamp).toLocaleTimeString()}
        </span>
      </div>
      <div className="message-content">
        {isUser ? (
          <p>{message.content}</p>
        ) : (
          <>
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
            </ReactMarkdown>
            {message.executedQueries && message.executedQueries.length > 0 && (
              <div className="executed-queries">
                {message.executedQueries.map((query, index) => (
                  <QueryResultDisplay key={index} query={query} index={index} />
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
});
