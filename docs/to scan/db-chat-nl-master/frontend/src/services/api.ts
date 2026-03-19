/**
 * API service for communicating with the backend.
 */

import type {
  ChatRequest,
  ChatResponse,
  DatabaseSchema,
  HealthStatus,
} from '../types/chat';

const API_BASE = '/api/v1';

class ApiError extends Error {
  constructor(
    public status: number,
    message: string
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

async function fetchApi<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE}${endpoint}`;

  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new ApiError(response.status, error.detail || 'Request failed');
  }

  return response.json();
}

/**
 * Task status response.
 */
export interface TaskStatusResponse {
  task_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  result?: ChatResponse;
  error?: string;
}

/**
 * Get task status.
 */
export async function getTaskStatus(taskId: string): Promise<TaskStatusResponse> {
  return fetchApi<TaskStatusResponse>(`/tasks/${taskId}`);
}

/**
 * Poll for task completion with timeout.
 */
async function pollTaskStatus(
  taskId: string,
  maxWaitMs: number = 300000, // 5 minutes max
  pollIntervalMs: number = 1000
): Promise<ChatResponse> {
  const startTime = Date.now();

  while (Date.now() - startTime < maxWaitMs) {
    const status = await getTaskStatus(taskId);

    if (status.status === 'completed' && status.result) {
      return status.result;
    }

    if (status.status === 'failed') {
      throw new ApiError(500, status.error || 'Query failed');
    }

    // Wait before next poll
    await new Promise(resolve => setTimeout(resolve, pollIntervalMs));
  }

  throw new ApiError(408, 'Query timed out');
}

/**
 * Send a chat message and receive a response.
 * Handles async queries by polling for results.
 */
export async function sendMessage(request: ChatRequest): Promise<ChatResponse> {
  const response = await fetchApi<ChatResponse>('/chat', {
    method: 'POST',
    body: JSON.stringify(request),
  });

  // If async, poll for results
  if (response.is_async && response.task_id) {
    return pollTaskStatus(response.task_id);
  }

  return response;
}

/**
 * Get health status of the API.
 */
export async function getHealth(): Promise<HealthStatus> {
  return fetchApi<HealthStatus>('/health');
}

/**
 * Get full database schema with columns.
 */
export async function getDatabaseSchema(): Promise<DatabaseSchema> {
  return fetchApi<DatabaseSchema>('/database/schema');
}

/**
 * Get list of loaded tables.
 */
export async function getTables(): Promise<{ tables: TableInfo[] }> {
  return fetchApi<{ tables: TableInfo[] }>('/database/tables');
}

export interface TableInfo {
  name: string;
  filename: string;
  row_count: number;
}

export interface UploadResult {
  message: string;
  table_name: string;
  row_count: number;
  columns: { name: string; type: string }[];
}

/**
 * Upload a JSON file.
 */
export async function uploadFile(file: File): Promise<UploadResult> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_BASE}/database/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Upload failed' }));
    throw new ApiError(response.status, error.detail || 'Upload failed');
  }

  return response.json();
}

/**
 * Delete a table.
 */
export async function deleteTable(tableName: string): Promise<void> {
  await fetchApi(`/database/tables/${tableName}`, {
    method: 'DELETE',
  });
}

/**
 * Refresh the database schema cache.
 */
export async function refreshSchema(): Promise<{ message: string; table_count: number }> {
  return fetchApi('/database/refresh-schema', {
    method: 'POST',
  });
}

/**
 * Clear a conversation.
 */
export async function clearConversation(conversationId: string): Promise<void> {
  await fetchApi(`/conversations/${conversationId}`, {
    method: 'DELETE',
  });
}

// ============ Auth API ============

export interface AuthUser {
  id: string;
  email: string;
  is_admin?: boolean;
}

export interface AuthResponse {
  user: AuthUser;
  access_token: string;
}

export interface AuthStatusResponse {
  available: boolean;
  provider: string;
}

/**
 * Get auth token from localStorage.
 */
export function getAuthToken(): string | null {
  return localStorage.getItem('auth_token');
}

/**
 * Set auth token in localStorage.
 */
export function setAuthToken(token: string): void {
  localStorage.setItem('auth_token', token);
}

/**
 * Remove auth token from localStorage.
 */
export function removeAuthToken(): void {
  localStorage.removeItem('auth_token');
}

/**
 * Get auth headers for authenticated requests.
 */
export function getAuthHeaders(): Record<string, string> {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/**
 * Check if auth service is available.
 */
export async function getAuthStatus(): Promise<AuthStatusResponse> {
  return fetchApi<AuthStatusResponse>('/auth/status');
}

/**
 * Register a new user.
 */
export async function register(email: string, password: string): Promise<AuthResponse> {
  return fetchApi<AuthResponse>('/auth/register', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
}

/**
 * Login user.
 */
export async function login(email: string, password: string): Promise<AuthResponse> {
  return fetchApi<AuthResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
}

/**
 * Get current user info.
 */
export async function getCurrentUser(): Promise<AuthUser> {
  return fetchApi<AuthUser>('/auth/me', {
    headers: getAuthHeaders(),
  });
}

/**
 * Logout user.
 */
export async function logout(): Promise<void> {
  try {
    await fetchApi('/auth/logout', {
      method: 'POST',
      headers: getAuthHeaders(),
    });
  } finally {
    removeAuthToken();
  }
}

// ============ Conversations API (Authenticated) ============

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationWithMessages extends Conversation {
  messages: ConversationMessage[];
}

export interface ConversationMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  created_at: string;
  metadata?: Record<string, unknown>;
}

/**
 * Get all conversations for current user.
 */
export async function getConversations(): Promise<{ conversations: Conversation[] }> {
  return fetchApi<{ conversations: Conversation[] }>('/conversations', {
    headers: getAuthHeaders(),
  });
}

/**
 * Create a new conversation.
 */
export async function createConversation(title?: string): Promise<Conversation> {
  return fetchApi<Conversation>('/conversations', {
    method: 'POST',
    headers: getAuthHeaders(),
    body: JSON.stringify({ title: title || 'New Chat' }),
  });
}

/**
 * Get a conversation with messages.
 */
export async function getConversation(id: string): Promise<ConversationWithMessages> {
  return fetchApi<ConversationWithMessages>(`/conversations/${id}`, {
    headers: getAuthHeaders(),
  });
}

/**
 * Update conversation title.
 */
export async function updateConversationTitle(id: string, title: string): Promise<void> {
  await fetchApi(`/conversations/${id}`, {
    method: 'PATCH',
    headers: getAuthHeaders(),
    body: JSON.stringify({ title }),
  });
}

/**
 * Delete a conversation.
 */
export async function deleteConversation(id: string): Promise<void> {
  await fetchApi(`/conversations/${id}`, {
    method: 'DELETE',
    headers: getAuthHeaders(),
  });
}

// ============ S3 API ============

export interface S3File {
  name: string;
  size: number;
  last_modified: string;
}

export interface S3FilesResponse {
  bucket: string;
  files: S3File[];
}

/**
 * Get list of JSON files in S3 bucket.
 */
export async function getS3Files(): Promise<S3FilesResponse> {
  return fetchApi<S3FilesResponse>('/s3/files');
}

/**
 * Load a JSON file from S3 into DuckDB.
 */
export async function loadFromS3(s3Path: string, tableName?: string): Promise<UploadResult> {
  return fetchApi<UploadResult>('/s3/load', {
    method: 'POST',
    body: JSON.stringify({ s3_path: s3Path, table_name: tableName }),
  });
}

// ============ Streaming API ============

export interface StreamThinkingStartEvent {
  type: 'thinking_start';
}

export interface StreamThinkingEvent {
  type: 'thinking';
  content: string;
}

export interface StreamThinkingEndEvent {
  type: 'thinking_end';
}

export interface StreamTextEvent {
  type: 'text';
  content: string;
}

export interface StreamToolStartEvent {
  type: 'tool_start';
  tool: string;
  query: string;
  reasoning?: string;
}

export interface StreamToolResultEvent {
  type: 'tool_result';
  query: string;
  success: boolean;
  rows?: number;
  time_ms?: number;
  columns?: string[];
  data?: unknown[][];
  error?: string;
}

export interface StreamErrorEvent {
  type: 'error';
  message: string;
}

export interface StreamDoneEvent {
  type: 'done';
  queries: Array<{
    query: string;
    success: boolean;
    rows?: number;
    time_ms?: number;
    error?: string;
  }>;
  conversation_id?: string;
}

export interface StreamHeartbeatEvent {
  type: 'heartbeat';
}

export interface StreamClarificationEvent {
  type: 'clarification_needed';
  question: string;
  options: string[];
  context?: string;
}

export interface StreamWaitingForClarificationEvent {
  type: 'waiting_for_clarification';
  question: string;
  options: string[];
}

export type StreamEvent =
  | StreamThinkingStartEvent
  | StreamThinkingEvent
  | StreamThinkingEndEvent
  | StreamTextEvent
  | StreamToolStartEvent
  | StreamToolResultEvent
  | StreamErrorEvent
  | StreamDoneEvent
  | StreamHeartbeatEvent
  | StreamClarificationEvent
  | StreamWaitingForClarificationEvent;

/**
 * Send a message with streaming response.
 * Calls the callback for each event received.
 */
export async function sendMessageStreaming(
  message: string,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
  conversationId?: string | null
): Promise<void> {
  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({
      message,
      conversation_id: conversationId || undefined,
    }),
    signal,
  });

  if (!response.ok) {
    throw new ApiError(response.status, 'Stream request failed');
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new ApiError(500, 'No response body');
  }

  const decoder = new TextDecoder();
  let buffer = '';

  try {
    while (true) {
      const { done, value } = await reader.read();

      if (done) break;

      buffer += decoder.decode(value, { stream: true });

      // Process complete SSE messages
      const lines = buffer.split('\n');
      buffer = lines.pop() || ''; // Keep incomplete line in buffer

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          if (data.trim()) {
            try {
              const event = JSON.parse(data) as StreamEvent;
              onEvent(event);
            } catch (e) {
              console.error('Failed to parse SSE event:', data);
            }
          }
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

// ============ Admin API ============

export interface AdminConversation {
  id: string;
  user_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  user_email: string;
  message_count: number;
}

export interface AdminConversationWithMessages extends AdminConversation {
  messages: ConversationMessage[];
}

export interface AdminUser {
  id: string;
  email: string;
  created_at: string | null;
  last_login_at: string | null;
  is_admin: boolean;
  conversation_count: number;
}

/**
 * Get all conversations from all users (admin only).
 */
export async function getAdminConversations(limit: number = 200): Promise<{ conversations: AdminConversation[] }> {
  return fetchApi<{ conversations: AdminConversation[] }>(`/admin/conversations?limit=${limit}`, {
    headers: getAuthHeaders(),
  });
}

/**
 * Get a specific conversation with messages (admin only).
 */
export async function getAdminConversation(id: string): Promise<AdminConversationWithMessages> {
  return fetchApi<AdminConversationWithMessages>(`/admin/conversations/${id}`, {
    headers: getAuthHeaders(),
  });
}

/**
 * Get all users (admin only).
 */
export async function getAdminUsers(): Promise<{ users: AdminUser[] }> {
  return fetchApi<{ users: AdminUser[] }>('/admin/users', {
    headers: getAuthHeaders(),
  });
}
