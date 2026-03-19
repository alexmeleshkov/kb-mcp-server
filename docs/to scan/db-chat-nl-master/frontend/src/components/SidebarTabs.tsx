/**
 * Sidebar tabs component with Chats, History, and Admin views.
 */

import { useState, useEffect, useCallback, memo } from 'react';
import {
  getConversations,
  deleteConversation,
  getAdminConversations,
  type Conversation,
  type AdminConversation
} from '../services/api';
import { useAuth } from '../hooks/useAuth';

type TabType = 'chats' | 'admin';

interface SidebarTabsProps {
  onSelectConversation?: (id: string) => void;
  onViewAdminConversation?: (id: string) => void;
  refreshTrigger?: number;
}

// Saved Chats List Component
function ChatsList({
  conversations,
  onSelect,
  onDelete,
  isLoading
}: {
  conversations: Conversation[];
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
  isLoading: boolean;
}) {
  if (isLoading) {
    return (
      <div className="loading-state">
        <span className="loading-spinner" />
        Loading...
      </div>
    );
  }

  if (conversations.length === 0) {
    return (
      <div className="empty-tab-state">
        <p>No saved chats</p>
        <p className="hint">Start a conversation and it will be saved here</p>
      </div>
    );
  }

  const formatDate = (dateStr: string): string => {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays} days ago`;
    return date.toLocaleDateString();
  };

  return (
    <div className="chats-list">
      {conversations.map(conv => (
        <div
          key={conv.id}
          className="chat-item"
          onClick={() => onSelect(conv.id)}
        >
          <span className="chat-title">{conv.title}</span>
          <span className="chat-date">{formatDate(conv.updated_at)}</span>
          <button
            className="chat-delete"
            onClick={(e) => {
              e.stopPropagation();
              if (confirm('Delete this conversation?')) {
                onDelete(conv.id);
              }
            }}
          >
            ×
          </button>
        </div>
      ))}
    </div>
  );
}


// Admin Panel Component - shows list only, clicking opens in main area
function AdminPanel({ onViewConversation }: { onViewConversation?: (id: string) => void }) {
  const [conversations, setConversations] = useState<AdminConversation[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadConversations();
  }, []);

  const loadConversations = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await getAdminConversations(200);
      setConversations(data.conversations);
    } catch (err) {
      setError('Failed to load conversations');
      console.error(err);
    } finally {
      setIsLoading(false);
    }
  };

  const formatDate = (dateStr: string): string => {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays} days ago`;
    return date.toLocaleDateString();
  };

  if (isLoading) {
    return (
      <div className="loading-state">
        <span className="loading-spinner" />
        Loading...
      </div>
    );
  }

  if (error) {
    return (
      <div className="empty-tab-state">
        <p>{error}</p>
        <button className="btn-secondary" onClick={loadConversations}>Retry</button>
      </div>
    );
  }

  if (conversations.length === 0) {
    return (
      <div className="empty-tab-state">
        <p>No conversations yet</p>
      </div>
    );
  }

  return (
    <div className="admin-list">
      {conversations.map(conv => (
        <div
          key={conv.id}
          className="chat-item admin-item"
          onClick={() => onViewConversation?.(conv.id)}
        >
          <span className="admin-user-badge">{conv.user_email}</span>
          <span className="chat-title">{conv.title}</span>
          <span className="chat-date">{formatDate(conv.updated_at)}</span>
        </div>
      ))}
    </div>
  );
}

export const SidebarTabs = memo(function SidebarTabs({
  onSelectConversation,
  onViewAdminConversation,
  refreshTrigger,
}: SidebarTabsProps) {
  const { isAuthenticated, isAdmin } = useAuth();
  const [activeTab, setActiveTab] = useState<TabType>('chats');
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [isLoadingChats, setIsLoadingChats] = useState(true);

  const fetchConversations = useCallback(async () => {
    if (!isAuthenticated) return;
    setIsLoadingChats(true);
    try {
      const data = await getConversations();
      setConversations(data.conversations);
    } catch (err) {
      console.error('Failed to load conversations:', err);
    } finally {
      setIsLoadingChats(false);
    }
  }, [isAuthenticated]);

  const handleDeleteConversation = async (id: string) => {
    try {
      await deleteConversation(id);
      setConversations(prev => prev.filter(c => c.id !== id));
    } catch (err) {
      console.error('Failed to delete conversation:', err);
    }
  };

  // Fetch on mount and when refreshTrigger changes
  useEffect(() => {
    fetchConversations();
  }, [fetchConversations, refreshTrigger]);

  return (
    <div className="sidebar-tabs">

      {/* Tab Header */}
      <div className="tabs-header">
        <button
          className={`tab-btn ${activeTab === 'chats' ? 'active' : ''}`}
          onClick={() => setActiveTab('chats')}
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
          </svg>
          Chats
          {conversations.length > 0 && <span className="tab-badge">{conversations.length}</span>}
        </button>
        {isAdmin && (
          <button
            className={`tab-btn admin-tab ${activeTab === 'admin' ? 'active' : ''}`}
            onClick={() => setActiveTab('admin')}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197" />
            </svg>
            Admin
          </button>
        )}
      </div>

      {/* Tab Content */}
      <div className="tabs-content">
        {activeTab === 'chats' && (
          <ChatsList
            conversations={conversations}
            onSelect={(id) => onSelectConversation?.(id)}
            onDelete={handleDeleteConversation}
            isLoading={isLoadingChats}
          />
        )}
        {activeTab === 'admin' && isAdmin && (
          <AdminPanel onViewConversation={onViewAdminConversation} />
        )}
      </div>
    </div>
  );
});
