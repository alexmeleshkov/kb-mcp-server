/**
 * Admin Conversation Viewer - Read-only view of any conversation for admins.
 */

import { useState, useEffect } from 'react';
import { getAdminConversation, type AdminConversationWithMessages } from '../services/api';

interface AdminConversationViewerProps {
  conversationId: string;
  onClose: () => void;
}

export function AdminConversationViewer({ conversationId, onClose }: AdminConversationViewerProps) {
  const [conversation, setConversation] = useState<AdminConversationWithMessages | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadConversation();
  }, [conversationId]);

  const loadConversation = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await getAdminConversation(conversationId);
      setConversation(data);
    } catch (err) {
      setError('Failed to load conversation');
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  };

  const formatDate = (dateStr: string): string => {
    const date = new Date(dateStr);
    return date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  if (isLoading) {
    return (
      <div className="admin-viewer">
        <div className="admin-viewer-loading">
          <span className="loading-spinner" />
          Loading conversation...
        </div>
      </div>
    );
  }

  if (error || !conversation) {
    return (
      <div className="admin-viewer">
        <div className="admin-viewer-error">
          <p>{error || 'Conversation not found'}</p>
          <button className="btn-secondary" onClick={onClose}>Go Back</button>
        </div>
      </div>
    );
  }

  return (
    <div className="admin-viewer">
      <div className="admin-viewer-header">
        <button className="admin-viewer-close" onClick={onClose}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M19 12H5M12 19l-7-7 7-7" />
          </svg>
          Back to Chat
        </button>
        <div className="admin-viewer-info">
          <span className="admin-viewer-badge">Admin View (Read-only)</span>
          <h2>{conversation.title}</h2>
          <div className="admin-viewer-meta">
            <span className="admin-viewer-user">{conversation.user_email}</span>
            <span className="admin-viewer-date">{formatDate(conversation.created_at)}</span>
          </div>
        </div>
      </div>

      <div className="admin-viewer-messages">
        {conversation.messages.length === 0 ? (
          <div className="admin-viewer-empty">No messages in this conversation</div>
        ) : (
          conversation.messages.map(msg => (
            <div key={msg.id} className={`admin-viewer-message ${msg.role}`}>
              <div className="admin-viewer-message-header">
                <span className="admin-viewer-message-role">
                  {msg.role === 'user' ? 'User' : 'Assistant'}
                </span>
                <span className="admin-viewer-message-time">{formatDate(msg.created_at)}</span>
              </div>
              <div className="admin-viewer-message-content">
                {msg.content}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
