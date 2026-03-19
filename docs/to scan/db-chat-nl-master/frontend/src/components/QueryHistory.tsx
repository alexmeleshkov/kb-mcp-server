/**
 * Component for displaying query history in the sidebar.
 */

import { memo, useState } from 'react';
import type { QueryHistoryItem } from '../hooks/useQueryHistory';

interface QueryHistoryProps {
  history: QueryHistoryItem[];
  onSelect: (question: string) => void;
  onRemove: (id: string) => void;
  onClear: () => void;
}

function formatTime(timestamp: string): string {
  const date = new Date(timestamp);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return 'Just now';
  if (diffMins < 60) return `${diffMins}m ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;
  return date.toLocaleDateString();
}

export const QueryHistory = memo(function QueryHistory({
  history,
  onSelect,
  onRemove,
  onClear,
}: QueryHistoryProps) {
  const [isExpanded, setIsExpanded] = useState(true);

  if (history.length === 0) {
    return null;
  }

  return (
    <div className="query-history-section">
      <div
        className="query-history-header"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <span className="query-history-icon">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="10" />
            <polyline points="12,6 12,12 16,14" />
          </svg>
        </span>
        <span className="query-history-title">Recent Queries</span>
        <span className="query-history-count">{history.length}</span>
        <span className={`query-history-chevron ${isExpanded ? 'expanded' : ''}`}>
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <polyline points="6,9 12,15 18,9" />
          </svg>
        </span>
      </div>

      {isExpanded && (
        <div className="query-history-list">
          {history.slice(0, 10).map(item => (
            <div
              key={item.id}
              className={`query-history-item ${item.successful ? '' : 'failed'}`}
              onClick={() => onSelect(item.question)}
              title={item.question}
            >
              <span className="query-history-item-text">{item.question}</span>
              <span className="query-history-item-time">{formatTime(item.timestamp)}</span>
              <button
                className="query-history-item-remove"
                onClick={(e) => {
                  e.stopPropagation();
                  onRemove(item.id);
                }}
                title="Remove from history"
              >
                ×
              </button>
            </div>
          ))}

          {history.length > 10 && (
            <div className="query-history-more">
              +{history.length - 10} more
            </div>
          )}

          <button className="query-history-clear" onClick={onClear}>
            Clear History
          </button>
        </div>
      )}
    </div>
  );
});
