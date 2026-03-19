/**
 * Chat-related TypeScript types.
 */

export interface QueryResult {
  columns: string[];
  rows: (string | number | boolean | null)[][];
  row_count: number;
  execution_time_ms: number;
  truncated: boolean;
  error: string | null;
}

export interface ExecutedQuery {
  query: string;
  success: boolean;
  rows?: number;
  error?: string;
  columns?: string[];
  data?: unknown[][];
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  sql_query?: string;
  query_result?: QueryResult;
  executedQueries?: ExecutedQuery[];
}

export interface ChatRequest {
  message: string;
  conversation_id?: string;
}

export interface ChatResponse {
  conversation_id: string;
  message: ChatMessage;
  success: boolean;
  error?: string;
  task_id?: string;
  is_async?: boolean;
}

export interface ColumnInfo {
  name: string;
  data_type: string;
  is_nullable: boolean;
  is_primary_key: boolean;
  is_foreign_key: boolean;
  foreign_key_reference: string | null;
}

export interface TableSchema {
  name: string;
  schema: string;
  full_name: string;
  row_count: number;
  columns: ColumnInfo[];
}

export interface DatabaseSchema {
  database_name: string;
  tables: TableSchema[];
}

export interface DatabaseInfo {
  database_name: string;
  table_count: number;
  tables: {
    name: string;
    column_count: number;
    row_count: number;
  }[];
}

export interface HealthStatus {
  status: 'healthy' | 'degraded';
  database_connected: boolean;
}
