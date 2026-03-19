"""
Abstract base class for database services.
Provides a common interface for PostgreSQL (RDS) and Azure SQL Server.
"""

from abc import ABC, abstractmethod
from typing import Optional

from ..models.database import DatabaseSchema
from ..schemas.chat import QueryResult


class BaseDatabaseService(ABC):
    """
    Abstract base class for database services.
    All database implementations must inherit from this class.
    """

    @abstractmethod
    def test_connection(self) -> bool:
        """Test database connectivity."""
        pass

    @abstractmethod
    def get_schema(self, refresh: bool = False) -> DatabaseSchema:
        """Retrieve database schema information."""
        pass

    @abstractmethod
    def execute_query(self, sql: str) -> QueryResult:
        """Execute a SQL query and return results."""
        pass

    @abstractmethod
    def get_loaded_tables(self) -> list[dict]:
        """Get list of all tables."""
        pass

    @abstractmethod
    def get_sample_data(self, table_name: str, limit: int = 5) -> QueryResult:
        """Get sample data from a table."""
        pass

    @abstractmethod
    def get_all_samples_for_prompt(self, limit_per_table: int = 3) -> dict[str, list[dict]]:
        """Get sample rows from all tables for LLM context."""
        pass

    @property
    @abstractmethod
    def db_type(self) -> str:
        """Return database type identifier (e.g., 'postgres', 'mssql')."""
        pass

    def validate_query(self, sql: str) -> tuple[bool, Optional[str]]:
        """
        Validate SQL query for safety.
        Returns (is_valid, error_message).
        """
        sql_upper = sql.strip().upper()

        # Allow SELECT or WITH (CTE) queries
        if not (sql_upper.startswith("SELECT") or sql_upper.startswith("WITH")):
            return False, "Only SELECT queries are allowed."

        # If it's a CTE, ensure it contains SELECT
        if sql_upper.startswith("WITH") and "SELECT" not in sql_upper:
            return False, "CTE must contain a SELECT statement."

        dangerous_keywords = [
            "INSERT", "UPDATE", "DELETE", "DROP", "TRUNCATE",
            "ALTER", "CREATE", "EXEC", "EXECUTE", "GRANT", "REVOKE"
        ]

        for keyword in dangerous_keywords:
            if f" {keyword} " in f" {sql_upper} " or sql_upper.startswith(f"{keyword} "):
                return False, f"Query contains forbidden keyword: {keyword}"

        return True, None
