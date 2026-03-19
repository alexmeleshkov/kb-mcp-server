# NL-to-SQL Learning Store with Weighted Similarity Scoring

**Language**: python
**Technology**: postgresql
**Feature**: learning-store
**Source project**: db-chat-nl-master
**Key files**: backend/app/services/learning_store.py, backend/app/services/app_data.py

---

## Overview

A persistent few-shot learning system that stores successful natural-language-to-SQL
query pairs in PostgreSQL and retrieves the most relevant ones as examples for future
LLM prompts. Similarity is scored using weighted keyword overlap with a usage-count
flywheel: more-used examples score higher. The system degrades gracefully to in-memory
mode when the database is unavailable.

Also includes `SchemaAnalyzer`, which inspects the database schema to detect non-obvious
naming conventions (e.g., dot-prefixed column names like `access.fan_id`) and generates
SQL hints that are injected into the LLM system prompt.

## Code

```python
# backend/app/services/learning_store.py

import re
import hashlib
from typing import Optional, Any
from collections import Counter

from ..models.database import DatabaseSchema


class LearningStore:
    """
    Persistent store for learned NL→SQL patterns.
    Falls back to in-memory if PostgreSQL is unavailable.
    """

    def __init__(self, database_id: str, database_type: str):
        self.database_id = database_id
        self.database_type = database_type
        self._memory_cache: list[dict] = []
        self._error_patterns: list[str] = []
        self._app_data = None

        try:
            from .app_data import get_app_data_service
            self._app_data = get_app_data_service()
            if self._app_data and self._app_data.is_available:
                self._load_from_rds()
        except Exception as e:
            pass  # Memory-only mode

    def _load_from_rds(self) -> None:
        """Warm in-memory cache from PostgreSQL on startup."""
        queries = self._app_data.get_learned_queries(
            database_id=self.database_id, success_only=True, limit=100
        )
        if queries:
            self._memory_cache = queries

        patterns = self._app_data.get_error_patterns(
            database_id=self.database_id, limit=50
        )
        if patterns:
            self._error_patterns = patterns

    def add_successful_query(
        self,
        question: str,
        sql_query: str,
        execution_time_ms: Optional[int] = None,
        row_count: Optional[int] = None
    ) -> None:
        """Record a successful NL→SQL pair. Increments usage count if seen before."""
        existing = self._find_similar_query(question)
        if existing:
            self._increment_usage(existing)
            return

        record = {
            'question': question, 'sql': sql_query,
            'execution_time_ms': execution_time_ms,
            'row_count': row_count, 'usage_count': 1
        }
        self._memory_cache.append(record)

        if self._app_data and self._app_data.is_available:
            result = self._app_data.save_learned_query(
                database_id=self.database_id,
                database_type=self.database_type,
                question=question, sql_query=sql_query, success=True,
                execution_time_ms=execution_time_ms, row_count=row_count
            )
            if result:
                record['id'] = result['id']

    def add_failed_pattern(self, sql_query: str, error: str) -> None:
        """Record a failed query's error pattern to avoid repeating the same mistake."""
        error_pattern = self._extract_error_pattern(error)
        if error_pattern and error_pattern not in self._error_patterns:
            self._error_patterns.append(error_pattern)
            if self._app_data and self._app_data.is_available:
                self._app_data.save_learned_query(
                    database_id=self.database_id,
                    database_type=self.database_type,
                    question='', sql_query=sql_query, success=False,
                    error_pattern=error_pattern
                )

    def get_similar_examples(self, question: str, max_examples: int = 3) -> list[dict]:
        """
        Return up to max_examples NL→SQL pairs most similar to the given question.
        Uses weighted keyword overlap + usage count boost.
        """
        if not self._memory_cache:
            return []

        question_lower = question.lower()
        question_words = set(question_lower.split())

        # Domain-specific term weights — aggregation words score higher
        key_terms = {
            'count': 2, 'how many': 3, 'number': 2,
            'percentage': 3, 'percent': 3, '%': 2,
            'average': 3, 'avg': 3, 'mean': 2,
            'total': 2, 'sum': 2,
            'list': 1, 'show': 1, 'get': 1,
            'top': 2, 'highest': 2, 'lowest': 2, 'best': 2, 'worst': 2,
            'first': 2, 'last': 2,
            'between': 2, 'before': 2, 'after': 2,
            'group': 2, 'by': 1,
        }

        scored = []
        for example in self._memory_cache:
            ex_words = set(example.get('question', '').lower().split())
            overlap = question_words & ex_words

            score = sum(key_terms.get(w, 1) for w in overlap)

            # Usage flywheel: more popular examples surface first
            usage = example.get('usage_count', 1)
            score *= (1 + min(usage, 10) * 0.1)

            if score > 0:
                scored.append((score, example))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {'question': ex['question'], 'sql': ex['sql']}
            for _, ex in scored[:max_examples]
        ]

    def get_error_patterns(self) -> list[str]:
        return self._error_patterns.copy()

    # ---------- Private helpers ----------

    def _find_similar_query(self, question: str) -> Optional[dict]:
        """Exact match by MD5 hash of lowercased question."""
        h = hashlib.md5(question.lower().strip().encode()).hexdigest()
        for ex in self._memory_cache:
            if hashlib.md5(ex.get('question', '').lower().strip().encode()).hexdigest() == h:
                return ex
        return None

    def _increment_usage(self, example: dict) -> None:
        example['usage_count'] = example.get('usage_count', 1) + 1
        if self._app_data and self._app_data.is_available and example.get('id'):
            self._app_data.increment_query_usage(example['id'])

    def _extract_error_pattern(self, error: str) -> Optional[str]:
        """Extract a reusable pattern from a SQL error message."""
        patterns = [
            r"Invalid column name '([^']+)'",
            r"Invalid object name '([^']+)'",
            r"Incorrect syntax near '([^']+)'",
            r'column "([^"]+)" does not exist',
            r'relation "([^"]+)" does not exist',
        ]
        for p in patterns:
            m = re.search(p, error, re.IGNORECASE)
            if m:
                return f"{p.split('(')[0].strip()}: {m.group(1)}"
        return error[:100] if len(error) > 100 else error


class SchemaAnalyzer:
    """
    Inspects database schema to auto-generate SQL hints for the LLM.
    Detects dot-prefixed column naming, datetime columns, and FK relationships.
    """

    def __init__(self, schema: DatabaseSchema, db_service: Any = None):
        self.schema = schema
        self.db_service = db_service
        self._analysis: Optional[dict] = None

    def analyze(self) -> dict:
        if self._analysis:
            return self._analysis
        self._analysis = {
            'column_naming': self._detect_column_naming(),
            'relationships': self._detect_relationships(),
            'domain_terms': self._extract_domain_terms(),
            'sql_hints': self._generate_sql_hints(),
        }
        return self._analysis

    def _detect_column_naming(self) -> dict:
        """Detect if columns use dot-prefix convention (e.g. 'access.fan_id')."""
        all_columns = [
            col.name
            for table in self.schema.tables
            for col in table.columns
        ]
        prefixed_count = sum(1 for c in all_columns if '.' in c)
        if prefixed_count > len(all_columns) * 0.5:
            return {
                'pattern': 'prefixed',
                'requires_brackets': True,
                'examples': [c for c in all_columns if '.' in c][:5]
            }
        return {'pattern': 'standard', 'requires_brackets': False, 'examples': []}

    def _detect_relationships(self) -> list[dict]:
        """Detect FK-like relationships by column name convention (_id suffix)."""
        relationships = []
        for table in self.schema.tables:
            for col in table.columns:
                clean = col.name.split('.')[-1].lower() if '.' in col.name else col.name.lower()
                if clean.endswith('_id') and clean != 'id':
                    ref_table = clean[:-3]
                    if any(t.name.lower() == ref_table for t in self.schema.tables):
                        relationships.append({
                            'from_table': table.name, 'from_column': col.name,
                            'to_table': ref_table, 'to_column': 'id'
                        })
        return relationships

    def _extract_domain_terms(self) -> dict:
        """Count word frequency across all table/column names."""
        all_names = []
        for table in self.schema.tables:
            all_names.append(table.name)
            for col in table.columns:
                clean = col.name.split('.')[-1] if '.' in col.name else col.name
                all_names.extend(clean.split('_'))
        return {
            w: c for w, c in Counter(n.lower() for n in all_names if len(n) > 2).most_common(20)
            if c >= 2
        }

    def _generate_sql_hints(self) -> list[str]:
        hints = []
        naming = self._detect_column_naming()
        if naming['requires_brackets']:
            hints.append(
                "Column names contain dots (e.g., 'table.column'). "
                "ALWAYS use [brackets]: SELECT [access.fan_id] FROM access"
            )
        for table in self.schema.tables:
            for col in table.columns:
                if 'datetime' in col.data_type.lower() or 'timestamp' in col.data_type.lower():
                    hints.append(
                        f"Use YEAR(), MONTH(), DAY() for date filtering. "
                        f"Date columns include: {table.name}.{col.name}"
                    )
                    break  # One hint per table is enough
        return hints

    def get_context_for_prompt(self) -> str:
        """Return a formatted string suitable for injection into the LLM system prompt."""
        analysis = self.analyze()
        sections = []
        if analysis['column_naming']['requires_brackets']:
            sections.append(
                "**IMPORTANT: Column Naming Convention**\n"
                "ALWAYS use [brackets]: `SELECT [table.column] FROM table`\n"
                f"Examples: {', '.join(analysis['column_naming']['examples'][:3])}"
            )
        if analysis['sql_hints']:
            sections.append(
                "**SQL Hints:**\n" + "\n".join(f"- {h}" for h in analysis['sql_hints'])
            )
        if analysis['relationships']:
            rel_text = [
                f"- {r['from_table']}.{r['from_column']} -> {r['to_table']}.{r['to_column']}"
                for r in analysis['relationships'][:5]
            ]
            sections.append("**Key Relationships:**\n" + "\n".join(rel_text))
        return "\n\n".join(sections)


# ---------- Module-level store registry (per database) ----------

_learning_stores: dict[str, LearningStore] = {}


def get_learning_store(database_id: str, database_type: str) -> LearningStore:
    key = f"{database_type}:{database_id}"
    if key not in _learning_stores:
        _learning_stores[key] = LearningStore(database_id, database_type)
    return _learning_stores[key]
```

## How It Works

1. **Graceful degradation**: The constructor tries to connect to PostgreSQL via
   `get_app_data_service()`. If that fails, the store silently operates from an
   in-memory list. This means the app always works even when the app-data database is
   misconfigured.

2. **Weighted keyword scoring**: Each word shared between the incoming question and a
   stored example earns 1 point by default. Aggregation words (`count`, `percentage`,
   `average`) earn 2-3 points because they strongly predict SQL structure. The total
   score is then multiplied by `(1 + min(usage, 10) * 0.1)`, so a 10-times-used example
   is worth 2× a single-use example at the same keyword overlap.

3. **Usage flywheel**: `_find_similar_query()` uses MD5 hashing to detect exact
   duplicates. When the same question is asked again, `_increment_usage()` bumps the
   counter both in memory and in PostgreSQL rather than inserting a duplicate row.

4. **Error pattern extraction**: SQL error messages are parsed with regexes to extract
   the problematic identifier (e.g., `Invalid column name 'fan.fan_name'`). The cleaned
   pattern is stored and surfaced in the LLM prompt so Claude knows to avoid that
   column name next time.

5. **SchemaAnalyzer dot-notation detection**: When more than 50% of columns contain a
   dot in their name (as in this project's Azure SQL schema: `access.fan_id`,
   `ticket.product_opponent_name`), the analyzer generates a mandatory hint instructing
   the LLM to always bracket those names. This prevents the most common SQL error in
   this schema.

6. **Auto-cleanup**: `AppDataService._cleanup_learned_queries()` is called after every
   `save_learned_query()` and deletes the oldest, lowest-usage records when the table
   exceeds 100 rows per database, keeping the few-shot set fresh.

## Usage

```python
# In llm.py — inject examples into the system prompt

from .learning_store import get_learning_store

few_shot_store = get_learning_store(database_id="azure_ipswich", database_type="azure")

# Retrieve similar examples before building the prompt
examples = few_shot_store.get_similar_examples(user_question, max_examples=3)
# examples = [{'question': '...', 'sql': '...'}, ...]

# After a successful query, record it
few_shot_store.add_successful_query(
    question=user_question,
    sql_query=executed_sql,
    execution_time_ms=450,
    row_count=12
)

# On failure, record the error pattern
few_shot_store.add_failed_pattern(sql_query=bad_sql, error=result.error)
```

## Related

- Technology: [[postgresql]]
- Technology: [[anthropic-claude]]
- Feature: [[learning-store]]
- Feature: [[natural-language-sql]]
- Project: [[db-chat-nl-master]]
