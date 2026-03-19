"""
Universal Learning Store for SQL query patterns.

This service provides persistent storage for learned SQL queries,
enabling the system to improve over time regardless of database type.

Uses RDS PostgreSQL for storage (via AppDataService).
"""

import re
import hashlib
from datetime import datetime
from typing import Optional, Any
from collections import Counter

from ..core.logging import get_logger
from ..models.database import DatabaseSchema

logger = get_logger(__name__)


class LearningStore:
    """
    Persistent store for learned SQL patterns.
    Uses RDS PostgreSQL for storage.
    """

    def __init__(self, database_id: str, database_type: str):
        """
        Initialize learning store for a specific database.

        Args:
            database_id: Unique identifier for the database (e.g., 'azure_ipswich')
            database_type: Type of database ('azure', 'postgres', 'duckdb')
        """
        self.database_id = database_id
        self.database_type = database_type
        self._memory_cache: list[dict] = []
        self._error_patterns: list[str] = []
        self._app_data = None

        # Try to get app data service
        try:
            from .app_data import get_app_data_service
            self._app_data = get_app_data_service()
            if self._app_data and self._app_data.is_available:
                logger.info(f"LearningStore initialized with RDS for {database_id}")
                self._load_from_rds()
            else:
                logger.info(f"LearningStore using memory-only mode for {database_id}")
        except Exception as e:
            logger.warning(f"LearningStore using memory-only mode: {e}")

    def _load_from_rds(self) -> None:
        """Load existing learned queries from RDS."""
        if not self._app_data or not self._app_data.is_available:
            return

        try:
            # Load successful queries
            queries = self._app_data.get_learned_queries(
                database_id=self.database_id,
                success_only=True,
                limit=100
            )
            if queries:
                self._memory_cache = queries
                logger.info(f"Loaded {len(queries)} learned queries from RDS")

            # Load error patterns
            patterns = self._app_data.get_error_patterns(
                database_id=self.database_id,
                limit=50
            )
            if patterns:
                self._error_patterns = patterns
                logger.info(f"Loaded {len(patterns)} error patterns")

        except Exception as e:
            logger.warning(f"Failed to load from RDS: {e}")

    def add_successful_query(
        self,
        question: str,
        sql_query: str,
        execution_time_ms: Optional[int] = None,
        row_count: Optional[int] = None
    ) -> None:
        """
        Record a successful query for future learning.

        Args:
            question: The natural language question
            sql_query: The SQL query that worked
            execution_time_ms: Query execution time
            row_count: Number of rows returned
        """
        # Check if similar query already exists
        existing = self._find_similar_query(question)

        if existing:
            # Update usage count
            self._increment_usage(existing)
            return

        record = {
            'question': question,
            'sql': sql_query,
            'execution_time_ms': execution_time_ms,
            'row_count': row_count,
            'usage_count': 1
        }

        # Add to memory cache
        self._memory_cache.append(record)

        # Persist to RDS
        if self._app_data and self._app_data.is_available:
            try:
                result = self._app_data.save_learned_query(
                    database_id=self.database_id,
                    database_type=self.database_type,
                    question=question,
                    sql_query=sql_query,
                    success=True,
                    execution_time_ms=execution_time_ms,
                    row_count=row_count
                )
                if result:
                    record['id'] = result['id']
            except Exception as e:
                logger.warning(f"Failed to save to RDS: {e}")

        logger.info(f"Learned new query pattern: {question[:50]}...")

    def add_failed_pattern(self, sql_query: str, error: str) -> None:
        """
        Record a failed query pattern to avoid in the future.

        Args:
            sql_query: The SQL that failed
            error: The error message
        """
        # Extract key error pattern
        error_pattern = self._extract_error_pattern(error)

        if error_pattern and error_pattern not in self._error_patterns:
            self._error_patterns.append(error_pattern)

            # Persist to RDS
            if self._app_data and self._app_data.is_available:
                try:
                    self._app_data.save_learned_query(
                        database_id=self.database_id,
                        database_type=self.database_type,
                        question='',
                        sql_query=sql_query,
                        success=False,
                        error_pattern=error_pattern
                    )
                except Exception as e:
                    logger.warning(f"Failed to save error pattern: {e}")

            logger.info(f"Recorded error pattern: {error_pattern[:50]}...")

    def get_similar_examples(self, question: str, max_examples: int = 3) -> list[dict]:
        """
        Get similar learned queries for few-shot prompting.

        Args:
            question: The user's question
            max_examples: Maximum number of examples to return

        Returns:
            List of similar query examples
        """
        if not self._memory_cache:
            return []

        question_lower = question.lower()
        question_words = set(question_lower.split())

        # Key terms with weights for matching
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
            ex_question = example.get('question', '').lower()
            ex_words = set(ex_question.split())
            overlap_words = question_words & ex_words

            # Calculate weighted score
            score = 0
            for word in overlap_words:
                score += key_terms.get(word, 1)

            # Boost by usage count
            usage = example.get('usage_count', 1)
            score *= (1 + min(usage, 10) * 0.1)

            if score > 0:
                scored.append((score, example))

        # Sort by score descending
        scored.sort(key=lambda x: x[0], reverse=True)

        return [
            {'question': ex['question'], 'sql': ex['sql']}
            for _, ex in scored[:max_examples]
        ]

    def get_error_patterns(self) -> list[str]:
        """Get list of known error patterns to avoid."""
        return self._error_patterns.copy()

    def _find_similar_query(self, question: str) -> Optional[dict]:
        """Find if a similar query already exists."""
        question_lower = question.lower().strip()
        question_hash = hashlib.md5(question_lower.encode()).hexdigest()

        for ex in self._memory_cache:
            ex_lower = ex.get('question', '').lower().strip()
            if hashlib.md5(ex_lower.encode()).hexdigest() == question_hash:
                return ex

        return None

    def _increment_usage(self, example: dict) -> None:
        """Increment usage count for an existing example."""
        example['usage_count'] = example.get('usage_count', 1) + 1

        # Update in RDS
        if self._app_data and self._app_data.is_available and example.get('id'):
            try:
                self._app_data.increment_query_usage(example['id'])
            except Exception as e:
                logger.warning(f"Failed to update usage count: {e}")

    def _extract_error_pattern(self, error: str) -> Optional[str]:
        """Extract a reusable pattern from an error message."""
        if not error:
            return None

        # Common SQL error patterns
        patterns = [
            r"Invalid column name '([^']+)'",
            r"Invalid object name '([^']+)'",
            r"Incorrect syntax near '([^']+)'",
            r"column \"([^\"]+)\" does not exist",
            r"relation \"([^\"]+)\" does not exist",
        ]

        for pattern in patterns:
            match = re.search(pattern, error, re.IGNORECASE)
            if match:
                return f"{pattern.split('(')[0].strip()}: {match.group(1)}"

        # Fallback: first 100 chars
        return error[:100] if len(error) > 100 else error


class SchemaAnalyzer:
    """
    Analyzes database schema to auto-generate context for LLM.
    Detects patterns, relationships, and domain-specific terms.
    """

    def __init__(self, schema: DatabaseSchema, db_service: Any = None):
        """
        Initialize schema analyzer.

        Args:
            schema: The database schema
            db_service: Database service for sampling data
        """
        self.schema = schema
        self.db_service = db_service
        self._analysis: Optional[dict] = None

    def analyze(self) -> dict:
        """
        Perform full schema analysis.

        Returns:
            dict with detected patterns, terms, and recommendations
        """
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
        """Detect column naming convention."""
        result = {
            'pattern': 'standard',
            'requires_brackets': False,
            'examples': []
        }

        all_columns = []
        for table in self.schema.tables:
            for col in table.columns:
                all_columns.append(col.name)

        # Check if columns have table prefix (e.g., "access.fan_id")
        prefixed_count = sum(1 for c in all_columns if '.' in c)

        if prefixed_count > len(all_columns) * 0.5:
            result['pattern'] = 'prefixed'
            result['requires_brackets'] = True
            result['examples'] = [c for c in all_columns if '.' in c][:5]

        return result

    def _detect_relationships(self) -> list[dict]:
        """Detect table relationships based on naming conventions."""
        relationships = []

        for table in self.schema.tables:
            for col in table.columns:
                col_name = col.name.lower()
                clean_name = col_name.split('.')[-1] if '.' in col_name else col_name

                if clean_name.endswith('_id') and clean_name != 'id':
                    ref_table = clean_name[:-3]

                    if any(t.name.lower() == ref_table for t in self.schema.tables):
                        relationships.append({
                            'from_table': table.name,
                            'from_column': col.name,
                            'to_table': ref_table,
                            'to_column': 'id'
                        })

        return relationships

    def _extract_domain_terms(self) -> dict:
        """Extract domain-specific terms from schema."""
        terms = {}

        all_names = []
        for table in self.schema.tables:
            all_names.append(table.name)
            for col in table.columns:
                clean_name = col.name.split('.')[-1] if '.' in col.name else col.name
                all_names.extend(clean_name.split('_'))

        word_counts = Counter(w.lower() for w in all_names if len(w) > 2)

        for word, count in word_counts.most_common(20):
            if count >= 2:
                terms[word] = count

        return terms

    def _generate_sql_hints(self) -> list[str]:
        """Generate SQL hints based on schema analysis."""
        hints = []

        naming = self._detect_column_naming()

        if naming['requires_brackets']:
            hints.append(
                "Column names contain dots (e.g., 'table.column'). "
                "ALWAYS use [brackets] around column names: SELECT [access.fan_id] FROM access"
            )

        datetime_cols = []
        for table in self.schema.tables:
            for col in table.columns:
                if 'datetime' in col.data_type.lower() or 'timestamp' in col.data_type.lower():
                    datetime_cols.append(f"{table.name}.{col.name}")

        if datetime_cols:
            hints.append(
                f"Use YEAR(), MONTH(), DAY() for date filtering. "
                f"Date columns: {', '.join(datetime_cols[:3])}"
            )

        return hints

    def get_context_for_prompt(self) -> str:
        """
        Generate context string for LLM prompt.

        Returns:
            Formatted string with schema analysis results
        """
        analysis = self.analyze()

        sections = []

        if analysis['column_naming']['requires_brackets']:
            sections.append(
                "**IMPORTANT: Column Naming Convention**\n"
                "This database uses prefixed column names. "
                "ALWAYS use [brackets]: `SELECT [table.column] FROM table`\n"
                f"Examples: {', '.join(analysis['column_naming']['examples'][:3])}"
            )

        if analysis['sql_hints']:
            sections.append(
                "**SQL Hints:**\n" +
                "\n".join(f"- {hint}" for hint in analysis['sql_hints'])
            )

        if analysis['relationships']:
            rel_text = []
            for rel in analysis['relationships'][:5]:
                rel_text.append(
                    f"- {rel['from_table']}.{rel['from_column']} -> {rel['to_table']}.{rel['to_column']}"
                )
            sections.append(
                "**Key Relationships:**\n" + "\n".join(rel_text)
            )

        return "\n\n".join(sections) if sections else ""


# Global learning store instances (per database)
_learning_stores: dict[str, LearningStore] = {}


def get_learning_store(database_id: str, database_type: str) -> LearningStore:
    """Get or create learning store for a database."""
    key = f"{database_type}:{database_id}"
    if key not in _learning_stores:
        _learning_stores[key] = LearningStore(database_id, database_type)
    return _learning_stores[key]
