# Abstract Database Service with Three Concrete Implementations

**Language**: python
**Technology**: fastapi
**Feature**: database-abstraction
**Source project**: db-chat-nl-master
**Key files**: backend/app/services/database_base.py, backend/app/services/database.py, backend/app/services/database_azure.py, backend/app/services/database_pg.py

---

## Overview

An Abstract Base Class (`BaseDatabaseService`) that defines a uniform interface for
three database backends — DuckDB (local/S3), Azure SQL Server, and PostgreSQL — enabling
runtime selection via a single `DB_MODE` environment variable. The ABC also implements
shared `validate_query()` logic (SELECT-only enforcement with word-boundary keyword
checks) so each concrete class inherits safety validation without duplication.

This pattern is valuable when a project must support multiple databases with the same
application code — for example during a migration, or when the same app is deployed in
different environments with different data sources.

## Code

```python
# backend/app/services/database_base.py

from abc import ABC, abstractmethod
from typing import Optional

from ..models.database import DatabaseSchema
from ..schemas.chat import QueryResult


class BaseDatabaseService(ABC):
    """
    Abstract base class for all database services.
    Concrete implementations: DuckDBDatabaseService, AzureSQLDatabaseService,
    PostgreSQLDatabaseService.
    """

    @abstractmethod
    def test_connection(self) -> bool:
        """Test database connectivity."""
        ...

    @abstractmethod
    def get_schema(self, refresh: bool = False) -> DatabaseSchema:
        """Retrieve database schema information."""
        ...

    @abstractmethod
    def execute_query(self, sql: str) -> QueryResult:
        """Execute a SQL query and return results."""
        ...

    @abstractmethod
    def get_loaded_tables(self) -> list[dict]:
        """Get list of all tables."""
        ...

    @abstractmethod
    def get_sample_data(self, table_name: str, limit: int = 5) -> QueryResult:
        """Get sample data from a table."""
        ...

    @abstractmethod
    def get_all_samples_for_prompt(self, limit_per_table: int = 3) -> dict[str, list[dict]]:
        """Get sample rows from all tables for LLM context."""
        ...

    @property
    @abstractmethod
    def db_type(self) -> str:
        """Return database type identifier: 'duckdb', 'azure', or 'postgres'."""
        ...

    def validate_query(self, sql: str) -> tuple[bool, Optional[str]]:
        """
        Shared SELECT-only safety validator. Inherited by all concrete classes.
        Returns (is_valid, error_message).

        Uses word-boundary checking (' keyword ') to avoid false positives
        inside column names (e.g., 'is_deleted' does not trigger 'DELETE').
        """
        sql_upper = sql.strip().upper()

        # Allow SELECT or WITH (CTE) queries only
        if not (sql_upper.startswith("SELECT") or sql_upper.startswith("WITH")):
            return False, "Only SELECT queries are allowed."

        if sql_upper.startswith("WITH") and "SELECT" not in sql_upper:
            return False, "CTE must contain a SELECT statement."

        dangerous_keywords = [
            "INSERT", "UPDATE", "DELETE", "DROP", "TRUNCATE",
            "ALTER", "CREATE", "EXEC", "EXECUTE", "GRANT", "REVOKE"
        ]

        # Pad both sides with a space to enforce word boundaries
        padded = f" {sql_upper} "
        for keyword in dangerous_keywords:
            if f" {keyword} " in padded or sql_upper.startswith(f"{keyword} "):
                return False, f"Query contains forbidden keyword: {keyword}"

        return True, None
```

```python
# backend/app/main.py — runtime selection via DB_MODE

import os
from fastapi import FastAPI

app = FastAPI()

@app.on_event("startup")
async def startup_event():
    db_mode = os.getenv("DB_MODE", "duckdb")

    if db_mode == "azure":
        from .services.database_azure import AzureSQLDatabaseService
        db_service = AzureSQLDatabaseService()
    elif db_mode == "postgres":
        from .services.database_pg import PostgreSQLDatabaseService
        db_service = PostgreSQLDatabaseService()
    else:
        from .services.database import DuckDBDatabaseService
        db_service = DuckDBDatabaseService()

    app.state.db_service = db_service


# All route handlers use the abstract type — no if/elif needed:
@router.get("/database/schema")
async def get_schema(request: Request):
    db_service: BaseDatabaseService = request.app.state.db_service
    schema = db_service.get_schema()
    return {"database_name": schema.database_name, "tables": [...]}
```

## How It Works

1. **ABC enforcement**: Python's `ABC` + `@abstractmethod` raises `TypeError` at class
   definition time (not at runtime) if a subclass fails to implement any of the six
   abstract methods. This makes the contract explicit and compiler-checkable.

2. **Shared `validate_query()`**: The validation logic lives in the base class rather
   than being copy-pasted into each concrete class. Word-boundary padding (`" keyword "`)
   prevents a column named `is_deleted` from triggering the `DELETE` check, while still
   catching `DELETE FROM` at the start of a query.

3. **Property `db_type`**: The `@property @abstractmethod` combo forces each class to
   expose its type as a string attribute. This is used by the learning store and LLM
   service to key their per-database state (e.g., `"azure_ipswich"` vs `"duckdb"`).

4. **State via `app.state`**: FastAPI's `app.state` is used as a lightweight IoC
   container. The startup hook creates exactly one `db_service` instance; all routes
   receive it via `request.app.state.db_service`. No global variables, no dependency
   injection framework needed.

5. **Schema caching**: Each concrete implementation caches the result of `get_schema()`
   in `self._schema_cache` and refreshes only when `refresh=True` is passed or the
   connection is lost. The LLM service calls `get_schema()` on every request but pays
   the DB round-trip only on the first call.

## Usage

```python
# Any route handler — works identically for all three backends:
from .services.database_base import BaseDatabaseService

@router.post("/chat/stream")
async def stream_chat(request: Request, chat_request: ChatRequest):
    db: BaseDatabaseService = request.app.state.db_service

    schema = db.get_schema()              # cached after first call
    samples = db.get_all_samples_for_prompt(limit_per_table=3)
    db_type = db.db_type                  # "duckdb" | "azure" | "postgres"
    db_id = getattr(db, 'database_id', db_type)

    # Pass execute_query as a callable — same signature for all implementations
    for event in llm_service.process_with_tools_streaming(
        execute_sql_func=db.execute_query,
        database_id=db_id,
        database_type=db_type,
        ...
    ):
        yield f"data: {json.dumps(event)}\n\n"
```

## Related

- Technology: [[fastapi]]
- Technology: [[duckdb]]
- Technology: [[azure-sql]]
- Technology: [[postgresql]]
- Feature: [[database-abstraction]]
- Feature: [[query-validation]]
- Project: [[db-chat-nl-master]]
