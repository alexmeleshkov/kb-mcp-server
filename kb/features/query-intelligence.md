# Query Intelligence

**uses**: [[anthropic-claude]], [[postgresql]], [[duckdb]], [[fastapi]]

---

## Overview

Query intelligence is a composite service layer that improves SQL generation over time through four mechanisms: LRU result caching, few-shot learning (static + learned), schema analysis for SQL hints, and pre-execution schema validation. All components are singletons scoped per Heroku dyno.

**Key characteristics**:
- `QueryCache`: LRU cache keyed by `MD5(normalized_question + schema_hash)`, max 100 entries
- `FewShotStore`: combines static Ipswich examples + RDS-learned examples + in-memory session examples, weighted by domain-term overlap + usage-count boost
- `SchemaAnalyzer`: detects column naming patterns (prefixed dot notation), FK relationships, datetime columns → generates SQL hints injected into LLM system prompt
- `QueryValidator`: schema-based pre-validation — blocks unknown tables, warns on ≤3 unknown columns (non-blocking)

---

## File Structure

```
backend/app/
  services/
    query_intelligence.py   # QueryCache, FewShotStore, QueryValidator, singletons
    learning_store.py       # LearningStore (RDS persistence) + SchemaAnalyzer
    ipswich_examples.py     # Static few-shot examples for Ipswich/Azure databases
```

---

## Implementation Patterns

### 1. QueryCache (query_intelligence.py)

**Key construction**: `MD5(question.lower().strip() + ":" + schema_hash)` — schema hash ensures cache is invalidated when schema changes.

**LRU eviction**: `OrderedDict` with `move_to_end()` on hit and `popitem(last=False)` when over 100-entry limit.

**Cache result shape**: stores the full result dict plus `cached_at` ISO timestamp.

### 2. FewShotStore (query_intelligence.py)

**Priority order for retrieval**: `learned_examples (RDS)` → `static_examples (ipswich_examples.py)` → `dynamic_examples (session memory)`.

**Ipswich detection**: `IPSWICH_DATABASE_IDS = {'azure_ipswich', 'ipswich', 'itfc'}` and `IPSWICH_DATABASE_TYPES = {'azure', 'postgres'}` — static Ipswich examples only loaded when database matches.

**Scoring algorithm**: weighted word-overlap using domain-specific term boosts:
```python
key_terms = {
    'ticket': 3, 'attendance': 3, 'hospitality': 4,
    'ballot': 4, 'merchandise': 3, 'percentage': 2, ...
}
score = sum(key_terms.get(word, 1) for word in overlap_words)
```
Sorted descending, top 3 returned. Deduplication by `seen_questions` set to prevent the same question appearing from multiple sources.

**Persistence**: successful queries delegated to `LearningStore.add_successful_query()`. Failed queries stored via `LearningStore.add_failed_pattern()`.

**Singleton keying**: `get_few_shot_store(database_id, database_type)` → key `"{database_type}:{database_id}"` in `_few_shot_stores` dict. One store per active database.

### 3. LearningStore (learning_store.py)

**Storage**: RDS PostgreSQL via `AppDataService.save_learned_query()` / `get_learned_queries()`. Falls back to memory-only mode if RDS unavailable.

**Startup load**: loads up to 100 successful queries and 50 error patterns from RDS on init.

**Deduplication**: MD5 hash of `question.lower().strip()` — exact match only (not fuzzy). Duplicate questions increment `usage_count` via `AppDataService.increment_query_usage()`.

**Usage-count boosting**: `score *= (1 + min(usage, 10) * 0.1)` — frequently used examples up to 2x weight at 10 uses.

**Error pattern extraction**: regex matching for common SQL error patterns (invalid column, invalid object, incorrect syntax). Persisted to RDS as `success=False` records with `error_pattern` field.

### 4. SchemaAnalyzer (learning_store.py)

**Column naming detection**: counts columns containing `.` — if >50% are prefixed, sets `requires_brackets=True`.

**SQL hint generated for Ipswich database**: "Column names contain dots (e.g., 'table.column'). ALWAYS use [brackets] around column names: `SELECT [access.fan_id] FROM access`"

**Relationship detection**: `_id` suffix columns → infers FK to `{col[:-3]}` table if that table exists in schema.

**Prompt context**: `get_context_for_prompt()` produces formatted markdown injected into Claude's system prompt alongside schema string.

### 5. QueryValidator (query_intelligence.py)

**Table check** (blocking): extracts FROM + JOIN table names via regex, compares against `available_tables` set. Returns `(False, error_message, context)` with list of available tables.

**Column check** (non-blocking): extracts word identifiers minus SQL keywords. If `potentially_missing` columns ≤3, returns `(True, "", context_with_suggestions)`. If >3, skips check (too many false positives).

**Error context generation** (`get_error_context()`): wraps raw DB error with schema dump and "did you mean" suggestions. Passed back to Claude as `tool_result` content.

---

## Dependencies

**Backend Python packages**:
- `collections.OrderedDict` — LRU cache implementation
- `hashlib.md5` — cache key generation
- `psycopg2` (via AppDataService) — RDS persistence

**Configuration (environment variables)**:
- No direct env vars — reads database settings via `BaseDatabaseService.database_id` and `db_type`

---

## Integration Points

**Called by** `llm.py` (chat service):
- `get_query_cache()` — check before LLM call, set after successful query
- `get_few_shot_store(database_id, database_type).get_similar_examples(question)` — inject into system prompt
- `get_query_validator().validate_against_schema(sql, schema)` — pre-execution check
- `get_few_shot_store().add_example(question, sql, success)` — after every tool_result

**Called by** `llm.py` (after schema load):
- `SchemaAnalyzer(schema, db_service).get_context_for_prompt()` — injected into system prompt

---

## ### db-chat-nl-master Implementation

- All four components active in production (Heroku `DB_MODE=azure`)
- `QueryCache` prevents re-querying identical questions within a dyno restart cycle (resets on each Heroku deploy)
- `FewShotStore` for `azure_ipswich` database loads both static Ipswich fan data examples and RDS-learned examples at startup
- `SchemaAnalyzer` detects bracket-required columns in Ipswich fan database — critical for correct T-SQL generation
- `QueryValidator` pre-validates against schema before sending SQL to Azure SQL Server — saves 60s timeout on bad table names
