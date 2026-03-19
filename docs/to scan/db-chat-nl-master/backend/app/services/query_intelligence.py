"""
Query Intelligence Service.
Provides validation, caching, and few-shot learning for better SQL generation.
"""

import re
import hashlib
import json
from datetime import datetime
from typing import Any, Optional
from collections import OrderedDict

from ..core.logging import get_logger
from ..models.database import DatabaseSchema

logger = get_logger(__name__)

# Lazy imports to avoid circular dependencies
def _get_ipswich_examples():
    from .ipswich_examples import get_ipswich_examples
    return get_ipswich_examples()

def _get_ipswich_glossary():
    from .ipswich_examples import get_ipswich_glossary
    return get_ipswich_glossary()

def _get_learning_store(database_id: str, database_type: str):
    from .learning_store import get_learning_store
    return get_learning_store(database_id, database_type)


class QueryCache:
    """LRU cache for query results."""

    def __init__(self, max_size: int = 100):
        self._cache: OrderedDict[str, dict] = OrderedDict()
        self._max_size = max_size

    def _make_key(self, question: str, schema_hash: str) -> str:
        """Create cache key from question and schema."""
        normalized = question.lower().strip()
        return hashlib.md5(f"{normalized}:{schema_hash}".encode()).hexdigest()

    def get(self, question: str, schema_hash: str) -> dict | None:
        """Get cached result if exists."""
        key = self._make_key(question, schema_hash)
        if key in self._cache:
            # Move to end (LRU)
            self._cache.move_to_end(key)
            logger.info(f"Cache hit for question: {question[:50]}...")
            return self._cache[key]
        return None

    def set(self, question: str, schema_hash: str, result: dict) -> None:
        """Cache a result."""
        key = self._make_key(question, schema_hash)
        self._cache[key] = {
            **result,
            "cached_at": datetime.now().isoformat()
        }
        self._cache.move_to_end(key)

        # Evict oldest if over limit
        while len(self._cache) > self._max_size:
            self._cache.popitem(last=False)


class FewShotStore:
    """Store successful query examples for few-shot learning."""

    # Known database identifiers for conditional static examples
    IPSWICH_DATABASE_IDS = {'azure_ipswich', 'ipswich', 'itfc'}
    IPSWICH_DATABASE_TYPES = {'azure', 'postgres'}  # postgres after migration from Azure

    def __init__(
        self,
        max_examples: int = 100,
        database_id: Optional[str] = None,
        database_type: Optional[str] = None
    ):
        self._examples: list[dict] = []
        self._max_examples = max_examples
        self._static_examples: list[dict] = []
        self._database_id = database_id
        self._database_type = database_type
        self._learning_store = None
        self._glossary = ""

        # Initialize learning store if database info provided
        if database_id and database_type:
            try:
                self._learning_store = _get_learning_store(database_id, database_type)
            except Exception as e:
                logger.warning(f"Failed to initialize learning store: {e}")

        # Load static examples only for matching databases
        self._load_static_examples()

    def _is_ipswich_database(self) -> bool:
        """Check if this is an Ipswich database."""
        if self._database_id and self._database_id.lower() in self.IPSWICH_DATABASE_IDS:
            return True
        if self._database_type and self._database_type.lower() in self.IPSWICH_DATABASE_TYPES:
            return True
        return False

    def _load_static_examples(self) -> None:
        """Load pre-defined examples based on database type."""
        try:
            # Only load Ipswich examples for Ipswich/Azure databases
            if self._is_ipswich_database():
                static = _get_ipswich_examples()
                self._static_examples = static
                self._glossary = _get_ipswich_glossary()
                logger.info(f"Loaded {len(static)} static Ipswich few-shot examples")
            else:
                logger.info(f"No static examples for database: {self._database_id} ({self._database_type})")
        except Exception as e:
            logger.warning(f"Failed to load static examples: {e}")

    def add_example(
        self,
        question: str,
        sql: str,
        success: bool = True,
        execution_time_ms: Optional[int] = None,
        row_count: Optional[int] = None
    ) -> None:
        """Add a successful query example."""
        if not success:
            # Record failed pattern for learning
            if self._learning_store:
                self._learning_store.add_failed_pattern(sql, "Query failed")
            return

        # Don't add duplicates in memory
        for ex in self._examples:
            if ex["question"].lower().strip() == question.lower().strip():
                return

        self._examples.append({
            "question": question,
            "sql": sql,
            "added_at": datetime.now().isoformat()
        })

        # Keep only recent examples in memory
        if len(self._examples) > self._max_examples:
            self._examples = self._examples[-self._max_examples:]

        # Persist to learning store (Supabase)
        if self._learning_store:
            self._learning_store.add_successful_query(
                question=question,
                sql_query=sql,
                execution_time_ms=execution_time_ms,
                row_count=row_count
            )

        logger.info(f"Added few-shot example: {question[:50]}...")

    def get_similar_examples(self, question: str, max_examples: int = 3) -> list[dict]:
        """Get similar examples for few-shot prompting."""
        # Get learned examples from Supabase if available
        learned_examples = []
        if self._learning_store:
            try:
                learned_examples = self._learning_store.get_similar_examples(question, max_examples)
            except Exception as e:
                logger.warning(f"Failed to get learned examples: {e}")

        # Combine: learned (highest priority) + static + dynamic
        all_examples = learned_examples + self._static_examples + self._examples

        if not all_examples:
            return []

        question_lower = question.lower()
        question_words = set(question_lower.split())

        # Key terms for boosted matching
        key_terms = {
            'ticket': 3, 'tickets': 3, 'bought': 2, 'purchased': 2,
            'attendance': 3, 'attended': 3, 'went': 2, 'game': 2, 'match': 2,
            'merchandise': 3, 'merch': 3, 'spend': 2,
            'hospitality': 4, 'vip': 3, 'premium': 3,
            'away': 3, 'home': 3,
            'percentage': 2, '%': 2, 'percent': 2,
            'first': 2, 'new': 2,
            'country': 2, 'british': 2, 'american': 2,
            'source': 2, 'fan': 1,
            'email': 2, 'phone': 2,
            'member': 2, 'membership': 2,
            'season': 2, 'year': 1,
            'ballot': 4
        }

        # Score examples by weighted word overlap
        scored = []
        seen_questions = set()  # Avoid duplicate questions
        for ex in all_examples:
            ex_question = ex.get("question", "").lower().strip()
            if ex_question in seen_questions:
                continue
            seen_questions.add(ex_question)

            ex_words = set(ex_question.split())
            overlap_words = question_words & ex_words

            # Calculate weighted score
            score = 0
            for word in overlap_words:
                score += key_terms.get(word, 1)

            if score > 0:
                scored.append((score, ex))

        # Sort by score descending
        scored.sort(key=lambda x: x[0], reverse=True)

        return [ex for _, ex in scored[:max_examples]]

    def get_glossary(self) -> str:
        """Return domain glossary (database-specific)."""
        return self._glossary

    def get_error_patterns(self) -> list[str]:
        """Get known error patterns to avoid."""
        if self._learning_store:
            return self._learning_store.get_error_patterns()
        return []


class QueryValidator:
    """Validates SQL queries against schema."""

    @staticmethod
    def extract_table_names(sql: str) -> set[str]:
        """Extract table names from SQL query."""
        # Normalize
        sql_clean = re.sub(r'--.*$', '', sql, flags=re.MULTILINE)  # Remove comments
        sql_clean = re.sub(r'/\*.*?\*/', '', sql_clean, flags=re.DOTALL)  # Remove block comments
        sql_clean = re.sub(r"'[^']*'", '', sql_clean)  # Remove string literals
        sql_clean = sql_clean.upper()

        tables = set()

        # FROM clause
        from_matches = re.findall(r'\bFROM\s+([A-Z_][A-Z0-9_]*)', sql_clean)
        tables.update(t.lower() for t in from_matches)

        # JOIN clause
        join_matches = re.findall(r'\bJOIN\s+([A-Z_][A-Z0-9_]*)', sql_clean)
        tables.update(t.lower() for t in join_matches)

        return tables

    @staticmethod
    def extract_column_refs(sql: str) -> set[str]:
        """Extract potential column references from SQL."""
        sql_clean = re.sub(r'--.*$', '', sql, flags=re.MULTILINE)
        sql_clean = re.sub(r'/\*.*?\*/', '', sql_clean, flags=re.DOTALL)
        sql_clean = re.sub(r"'[^']*'", '', sql_clean)

        # Find identifiers that look like columns (lowercase, may have table prefix)
        # Pattern: word.word or just word (excluding SQL keywords)
        keywords = {
            'SELECT', 'FROM', 'WHERE', 'AND', 'OR', 'NOT', 'IN', 'IS', 'NULL',
            'JOIN', 'LEFT', 'RIGHT', 'INNER', 'OUTER', 'ON', 'AS', 'BY',
            'GROUP', 'ORDER', 'HAVING', 'LIMIT', 'OFFSET', 'DISTINCT',
            'COUNT', 'SUM', 'AVG', 'MIN', 'MAX', 'CASE', 'WHEN', 'THEN',
            'ELSE', 'END', 'CAST', 'COALESCE', 'NULLIF', 'WITH', 'ASC', 'DESC',
            'BETWEEN', 'LIKE', 'ILIKE', 'EXISTS', 'UNION', 'ALL', 'TRUE', 'FALSE'
        }

        # Find all word patterns
        words = re.findall(r'\b([A-Za-z_][A-Za-z0-9_]*)\b', sql_clean)
        columns = set()

        for word in words:
            if word.upper() not in keywords:
                columns.add(word.lower())

        return columns

    def validate_against_schema(
        self,
        sql: str,
        schema: DatabaseSchema
    ) -> tuple[bool, str, dict[str, Any]]:
        """
        Validate SQL against schema.

        Returns:
            (is_valid, error_message, context_for_retry)
        """
        # Get available tables and columns
        available_tables = {t.name.lower() for t in schema.tables}
        table_columns = {}
        for table in schema.tables:
            table_columns[table.name.lower()] = [c.name.lower() for c in table.columns]

        # Extract referenced tables
        referenced_tables = self.extract_table_names(sql)

        # Check for non-existent tables
        missing_tables = referenced_tables - available_tables
        if missing_tables:
            context = {
                "missing_tables": list(missing_tables),
                "available_tables": list(available_tables),
                "suggestion": f"Available tables are: {', '.join(sorted(available_tables))}"
            }
            return (
                False,
                f"Table(s) not found: {', '.join(missing_tables)}. "
                f"Available tables: {', '.join(sorted(available_tables))}",
                context
            )

        # Check columns for referenced tables
        referenced_columns = self.extract_column_refs(sql)

        # Build available columns list
        all_available_columns = set()
        for cols in table_columns.values():
            all_available_columns.update(cols)

        # Find potentially missing columns
        potentially_missing = referenced_columns - all_available_columns - available_tables

        # Filter out known SQL functions and keywords that might be misidentified
        sql_functions = {
            'count', 'sum', 'avg', 'min', 'max', 'lower', 'upper', 'length',
            'trim', 'concat', 'substring', 'replace', 'coalesce', 'cast',
            'date', 'year', 'month', 'day', 'now', 'current_date', 'extract'
        }
        potentially_missing -= sql_functions

        if potentially_missing and len(potentially_missing) <= 3:
            # Only warn if small number (might be typos)
            context = {
                "potentially_missing_columns": list(potentially_missing),
                "available_columns_by_table": table_columns,
                "suggestion": "Check column names. Available columns by table:\n" +
                    "\n".join(f"  {t}: {', '.join(cols)}" for t, cols in table_columns.items())
            }
            # Don't block - let DuckDB give precise error
            return (True, "", context)

        return (True, "", {})

    def get_error_context(
        self,
        error: str,
        sql: str,
        schema: DatabaseSchema
    ) -> str:
        """
        Create detailed error context for LLM retry.
        """
        available_tables = {t.name.lower() for t in schema.tables}
        table_columns = {}
        for table in schema.tables:
            table_columns[table.name.lower()] = [c.name.lower() for c in table.columns]

        context_parts = [
            f"Query failed with error: {error}",
            "",
            "Available schema:",
        ]

        for table_name, columns in table_columns.items():
            context_parts.append(f"  Table '{table_name}': {', '.join(columns)}")

        # Try to identify specific issue
        error_lower = error.lower()

        if "column" in error_lower and "not found" in error_lower:
            # Extract column name from error
            match = re.search(r"column ['\"]?(\w+)['\"]?", error_lower)
            if match:
                bad_col = match.group(1)
                # Find similar columns
                all_cols = []
                for cols in table_columns.values():
                    all_cols.extend(cols)
                similar = [c for c in all_cols if bad_col in c or c in bad_col]
                if similar:
                    context_parts.append(f"\nDid you mean one of these columns? {', '.join(similar)}")

        elif "table" in error_lower and "not found" in error_lower:
            context_parts.append(f"\nAvailable tables: {', '.join(sorted(available_tables))}")

        return "\n".join(context_parts)


# Global instances (singleton pattern for Heroku single-worker)
_query_cache: QueryCache | None = None
_few_shot_stores: dict[str, FewShotStore] = {}
_query_validator: QueryValidator | None = None


def get_query_cache() -> QueryCache:
    global _query_cache
    if _query_cache is None:
        _query_cache = QueryCache()
    return _query_cache


def get_few_shot_store(
    database_id: Optional[str] = None,
    database_type: Optional[str] = None
) -> FewShotStore:
    """
    Get or create a FewShotStore for a specific database.

    Args:
        database_id: Unique database identifier (e.g., 'azure_ipswich')
        database_type: Database type ('azure', 'postgres', 'duckdb')

    Returns:
        FewShotStore configured for the database
    """
    global _few_shot_stores

    # Create a key for the store
    key = f"{database_type or 'default'}:{database_id or 'default'}"

    if key not in _few_shot_stores:
        _few_shot_stores[key] = FewShotStore(
            database_id=database_id,
            database_type=database_type
        )

    return _few_shot_stores[key]


def get_query_validator() -> QueryValidator:
    global _query_validator
    if _query_validator is None:
        _query_validator = QueryValidator()
    return _query_validator
