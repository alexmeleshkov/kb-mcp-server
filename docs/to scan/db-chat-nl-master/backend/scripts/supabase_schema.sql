-- Supabase Schema for DB Chat NL
-- Run this in Supabase SQL Editor: https://supabase.com/dashboard/project/[PROJECT_ID]/sql

-- ============================================
-- CONVERSATIONS TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT 'New Chat',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index for fast user lookups
CREATE INDEX IF NOT EXISTS idx_conversations_user_id ON conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_conversations_updated_at ON conversations(updated_at DESC);

-- Enable Row Level Security
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;

-- Users can only see their own conversations
CREATE POLICY "Users can view own conversations" ON conversations
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can create own conversations" ON conversations
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own conversations" ON conversations
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Users can delete own conversations" ON conversations
    FOR DELETE USING (auth.uid() = user_id);

-- ============================================
-- MESSAGES TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index for fast conversation lookups
CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_messages_created_at ON messages(created_at);

-- Enable Row Level Security
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;

-- Users can only see messages from their conversations
CREATE POLICY "Users can view messages from own conversations" ON messages
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM conversations
            WHERE conversations.id = messages.conversation_id
            AND conversations.user_id = auth.uid()
        )
    );

CREATE POLICY "Users can create messages in own conversations" ON messages
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM conversations
            WHERE conversations.id = messages.conversation_id
            AND conversations.user_id = auth.uid()
        )
    );

CREATE POLICY "Users can delete messages from own conversations" ON messages
    FOR DELETE USING (
        EXISTS (
            SELECT 1 FROM conversations
            WHERE conversations.id = messages.conversation_id
            AND conversations.user_id = auth.uid()
        )
    );

-- ============================================
-- SERVICE ROLE BYPASS (for backend)
-- ============================================
-- The service_role key bypasses RLS, allowing backend to manage all data

-- ============================================
-- HELPFUL VIEWS
-- ============================================

-- View for conversation list with message count
CREATE OR REPLACE VIEW conversation_summaries AS
SELECT
    c.id,
    c.user_id,
    c.title,
    c.created_at,
    c.updated_at,
    COUNT(m.id) as message_count,
    MAX(m.created_at) as last_message_at
FROM conversations c
LEFT JOIN messages m ON m.conversation_id = c.id
GROUP BY c.id, c.user_id, c.title, c.created_at, c.updated_at;

-- ============================================
-- FUNCTIONS
-- ============================================

-- Auto-update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for conversations
DROP TRIGGER IF EXISTS conversations_updated_at ON conversations;
CREATE TRIGGER conversations_updated_at
    BEFORE UPDATE ON conversations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at();

-- ============================================
-- SAMPLE DATA (optional, for testing)
-- ============================================
-- Uncomment to create test data after you have a user

-- INSERT INTO conversations (user_id, title) VALUES
--     ('YOUR_USER_ID_HERE', 'Test Conversation 1'),
--     ('YOUR_USER_ID_HERE', 'Test Conversation 2');

-- ============================================
-- LEARNED QUERIES TABLE (Universal Learning)
-- ============================================
-- Stores successful queries for few-shot learning
-- Works across all database types (Azure, RDS, etc.)

CREATE TABLE IF NOT EXISTS learned_queries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    database_id TEXT NOT NULL,           -- Identifier for the database (e.g., 'azure_ipswich', 'rds_demo')
    database_type TEXT NOT NULL,         -- Type: 'azure', 'postgres', 'duckdb'
    question TEXT NOT NULL,              -- User's natural language question
    sql_query TEXT NOT NULL,             -- The SQL that worked
    success BOOLEAN NOT NULL DEFAULT true,
    execution_time_ms INTEGER,           -- How long it took
    row_count INTEGER,                   -- Results returned
    error_pattern TEXT,                  -- If failed, what error (for learning what to avoid)
    usage_count INTEGER DEFAULT 1,       -- How many times this pattern was used
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_used_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for fast lookups
CREATE INDEX IF NOT EXISTS idx_learned_queries_database_id ON learned_queries(database_id);
CREATE INDEX IF NOT EXISTS idx_learned_queries_database_type ON learned_queries(database_type);
CREATE INDEX IF NOT EXISTS idx_learned_queries_success ON learned_queries(success);
CREATE INDEX IF NOT EXISTS idx_learned_queries_usage ON learned_queries(usage_count DESC);

-- No RLS needed - this is system-level data, not user-specific
-- Service role will manage this table

-- ============================================
-- SCHEMA CACHE TABLE (Optional - for faster startup)
-- ============================================
CREATE TABLE IF NOT EXISTS schema_cache (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    database_id TEXT NOT NULL UNIQUE,
    database_type TEXT NOT NULL,
    schema_json JSONB NOT NULL,          -- Full schema as JSON
    column_patterns JSONB,               -- Detected patterns (e.g., prefixed columns)
    domain_terms JSONB,                  -- Auto-discovered domain terms
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_schema_cache_database_id ON schema_cache(database_id);

-- ============================================
-- VERIFICATION
-- ============================================
-- Run these to verify tables were created:

-- SELECT * FROM conversations LIMIT 5;
-- SELECT * FROM messages LIMIT 5;
-- SELECT * FROM conversation_summaries LIMIT 5;
-- SELECT * FROM learned_queries LIMIT 5;
-- SELECT * FROM schema_cache LIMIT 5;
