/**
 * Ipswich Town Fan Data Insights
 */

import { useState, useCallback, useEffect } from 'react';
import { ChatContainer } from './components/ChatContainer';
import { DataViewer } from './components/DataViewer';
import { SidebarTabs } from './components/SidebarTabs';
import { AuthPage } from './components/AuthPage';
import { AdminConversationViewer } from './components/AdminConversationViewer';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { getDatabaseSchema } from './services/api';
import type { TableSchema } from './types/chat';
import './styles/index.css';

type ViewMode = 'chat' | 'data' | 'admin-view';

function AppContent() {
  const [chatKey, setChatKey] = useState(0);
  const [viewMode, setViewMode] = useState<ViewMode>('chat');
  const [selectedTable, setSelectedTable] = useState<string | null>(null);
  const [tables, setTables] = useState<TableSchema[]>([]);
  const [selectedConversationId, setSelectedConversationId] = useState<string | null>(null);
  const [adminViewConversationId, setAdminViewConversationId] = useState<string | null>(null);

  const { user, logout } = useAuth();

  // Fetch database schema for suggestions
  useEffect(() => {
    getDatabaseSchema()
      .then(schema => setTables(schema.tables))
      .catch(() => setTables([]));
  }, []);

  const handleNewChat = useCallback(() => {
    setChatKey(prev => prev + 1);
    setViewMode('chat');
    setSelectedTable(null);
    setSelectedConversationId(null);
    setAdminViewConversationId(null);
  }, []);

  const handleViewAdminConversation = useCallback((conversationId: string) => {
    setAdminViewConversationId(conversationId);
    setViewMode('admin-view');
  }, []);

  const handleClearChat = useCallback(() => {
    setChatKey(prev => prev + 1);
  }, []);

  const handleCloseDataViewer = useCallback(() => {
    setViewMode('chat');
    setSelectedTable(null);
  }, []);

  const handleSelectConversation = useCallback((conversationId: string) => {
    setSelectedConversationId(conversationId);
    setChatKey(prev => prev + 1);
    setViewMode('chat');
  }, []);

  return (
    <div className="app">
      <aside className="sidebar">
        {/* Logo / Header */}
        <div className="sidebar-header">
          <div className="logo-circle">IT</div>
          <div className="logo-text">
            <h1>Ipswich Town</h1>
            <p>Fan Data Insights</p>
          </div>
        </div>

        {/* New Chat Button */}
        <button className="new-chat-btn" onClick={handleNewChat}>
          + New Chat
        </button>

        {/* Sidebar Tabs - Chats */}
        <SidebarTabs
          onSelectConversation={handleSelectConversation}
          onViewAdminConversation={handleViewAdminConversation}
          refreshTrigger={chatKey}
        />

        {/* User Menu */}
        {user && (
          <div className="user-menu">
            <div className="user-info">
              <span className="user-email">{user.email}</span>
              <button className="logout-btn" onClick={logout}>
                Logout
              </button>
            </div>
          </div>
        )}
      </aside>

      <main className="main-content">
        {viewMode === 'admin-view' && adminViewConversationId ? (
          <AdminConversationViewer
            conversationId={adminViewConversationId}
            onClose={handleNewChat}
          />
        ) : viewMode === 'data' && selectedTable ? (
          <DataViewer
            tableName={selectedTable}
            onClose={handleCloseDataViewer}
          />
        ) : (
          <ChatContainer
            key={chatKey}
            onClearChat={handleClearChat}
            tables={tables}
            conversationId={selectedConversationId}
          />
        )}
      </main>
    </div>
  );
}

function App() {
  return (
    <AuthProvider>
      <AuthWrapper />
    </AuthProvider>
  );
}

function AuthWrapper() {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="loading-page">
        <div className="loading-spinner" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <AuthPage />;
  }

  return <AppContent />;
}

export default App;
