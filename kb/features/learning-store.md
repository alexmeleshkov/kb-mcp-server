# Learning Store

**uses**: [[postgresql]], [[psycopg2]], [[anthropic-claude]]

---

## Overview

Persistent store for successful NL→SQL pairs that improves query generation over time. Successful queries are saved to RDS `learned_queries` table and retrieved as weighted few-shot examples for future queries. Similarity scoring uses word overlap with domain-term boosting and usage frequency weighting.

**Key characteristics**:
- RDS-backed persistence with in-memory cache (`_memory_cache: list[dict]`)
- Falls back to memory-only mode if RDS unavailable
- Weighted similarity scoring: word overlap × domain term weights × usage count boost
- Error patterns (failed SQL) also stored to help Claude avoid known mistakes
- Per-database scoping: each `database_id` has its own `LearningStore` instance
- Max 100 records per database — oldest/lowest-usage evicted automatically

---

## File Structure

```
backend/app/
  services/
    learning_store.py      # LearningStore + SchemaAnalyzer classes
    query_intelligence.py  # FewShotStore — wraps LearningStore for LLM prompting
    app_data.py            # AppDataService — RDS persistence methods
```

---

## Implementation Patterns

### 1. LearningStore (learning_store.py)

**Initialization**:
- Keyed by `(database_id, database_type)` — e.g., `('azure_ipswich', 'azure')`
- On init, calls `_load_from_rds()` to populate `_memory_cache` from `learned_queries` table (limit 100, success only)
- Also loads error patterns from failed entries

**`add_successful_query(question, sql, execution_time_ms, row_count)`**:
1. Checks `_find_similar_query(question)` — MD5 hash comparison (normalized lowercase)
2. If similar exists: `_increment_usage()` only
3. If new: append to `_memory_cache`, persist via `app_data.save_learned_query()`
4. RDS record gets `id` stored back in memory cache for usage count updates

**`get_similar_examples(question, max_examples=3)`**:

Scoring algorithm:
```python
key_terms = {
    'count': 2, 'how many': 3, 'number': 2,
    'percentage': 3, 'percent': 3,
    'average': 3, 'avg': 3, 'mean': 2,
    'total': 2, 'sum': 2,
    'top': 2, 'highest': 2, 'lowest': 2, 'best': 2, 'worst': 2,
    'between': 2, 'before': 2, 'after': 2,
    'group': 2,
    ...
}
# score = sum(key_terms.get(word, 1) for word in overlap_words)
# score *= (1 + min(usage_count, 10) * 0.1)  # usage boost up to +100%
```

Returns top N by score; only returns examples with `score > 0`.

**`add_failed_pattern(sql, error)`**: Extracts canonical error pattern via regex (column names, table names from SQL Server / PostgreSQL error messages), deduplicates, persists to RDS with `success=False`.

**`_cleanup_learned_queries()`**: Called after each insert. If `COUNT(*) > 100`, deletes `(count - 100 + 10)` records ordered by `usage_count ASC, last_used_at ASC`.

### 2. FewShotStore (query_intelligence.py)

**Priority chain** in `get_similar_examples()`:
1. Learned examples from `LearningStore` (RDS-backed)
2. Static examples from `ipswich_examples.py` (only for Ipswich DB IDs)
3. Dynamic examples from current session

**Deduplication**: `seen_questions` set prevents the same question appearing from multiple sources.

**Domain term weights** for Ipswich databases:
```python
key_terms = {
    'ticket': 3, 'tickets': 3, 'bought': 2, 'purchased': 2,
    'attendance': 3, 'attended': 3, 'game': 2, 'match': 2,
    'merchandise': 3, 'merch': 3, 'spend': 2,
    'hospitality': 4, 'vip': 3, 'premium': 3,
    'away': 3, 'home': 3,
    'ballot': 4,
    ...
}
```

**Glossary**: `get_glossary()` returns domain-specific terminology string from `ipswich_examples.py` — injected into LLM system prompt for Ipswich databases.

### 3. SchemaAnalyzer (learning_store.py)

Analyzes schema to auto-generate SQL hints:
- `_detect_column_naming()`: detects `table.column` prefix pattern (50%+ threshold)
- `_detect_relationships()`: finds `_id` suffix columns that match table names
- `_extract_domain_terms()`: word frequency analysis on all table/column names, min count 2
- `_generate_sql_hints()`: generates bracket-notation hint for prefixed column names, date function hints for datetime columns

`get_context_for_prompt()` returns formatted string injected into Claude system prompt.

---

## Dependencies

**Backend Python packages**:
- `psycopg2` — via `AppDataService` for RDS operations
- `hashlib` (stdlib) — MD5 for duplicate detection
- `re` (stdlib) — error pattern extraction

**Database schema** (rds_schema.sql):
```sql
CREATE TABLE learned_queries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    database_id VARCHAR(100) NOT NULL,
    database_type VARCHAR(50) NOT NULL,
    question TEXT NOT NULL,
    sql_query TEXT NOT NULL,
    success BOOLEAN NOT NULL DEFAULT TRUE,
    execution_time_ms INTEGER,
    row_count INTEGER,
    error_pattern TEXT,
    usage_count INTEGER DEFAULT 1,
    last_used_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## Error Handling

- RDS unavailable: falls back to memory-only mode silently (warns in log)
- Failed RDS persist: `logger.warning(f"Failed to save to RDS: {e}")` — does not raise, in-memory still updated
- Failed similarity lookup: logs warning, returns empty list (graceful degradation)

---

## ### db-chat-nl-master Implementation

- `_learning_stores: dict[str, LearningStore]` — module-level dict keyed by `"type:id"`
- Database IDs used in production: `azure_ipswich` (Azure SQL mode), `postgres_ipswich` (PostgreSQL mode after migration)
- Static Ipswich few-shot examples hardcoded in `ipswich_examples.py` — loaded only when `database_id in {'azure_ipswich', 'ipswich', 'itfc'}`
- Admin endpoint `POST /admin/clear-learning-cache` clears all learned queries for a database (requires `ADMIN_API_KEY` header, default `'ipswich-admin-2024'`)
