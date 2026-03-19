# Schema Introspection

**uses**: [[fastapi]], [[duckdb]], [[postgresql]], [[azure-sql]], [[pydantic]]

---

## Overview

Automatic database schema discovery across three database backends (DuckDB, Azure SQL Server, PostgreSQL). The extracted schema is provided to Claude as a compact string representation for SQL generation context, plus served via REST endpoints for frontend schema display.

**Key characteristics**:
- Unified `DatabaseSchema` / `TableSchema` / `ColumnSchema` Pydantic models across all backends
- `get_schema(refresh=False)` — cached by default, force refresh via parameter
- `to_compact_string()` produces schema representation for LLM prompt
- `get_all_samples_for_prompt(limit_per_table=3)` — sample rows for LLM context
- Schema exposed via `GET /database/schema` and `GET /database/info`

---

## File Structure

```
backend/app/
  services/
    database.py           # DuckDB — INFORMATION_SCHEMA + local file introspection
    database_azure.py     # Azure SQL Server — sys.tables + sys.columns + FK detection
    database_pg.py        # PostgreSQL — information_schema queries
    database_base.py      # BaseDatabaseService ABC — defines interface
  models/
    database.py           # DatabaseSchema, TableSchema, ColumnSchema dataclasses
  api/
    routes.py             # GET /database/schema, GET /database/info endpoints
```

---

## Implementation Patterns

### 1. Data Models (models/database.py)

```python
@dataclass
class ColumnSchema:
    name: str
    data_type: str
    is_nullable: bool = True
    is_primary_key: bool = False
    is_foreign_key: bool = False
    foreign_key_reference: Optional[str] = None  # e.g. "other_table.id"

@dataclass
class TableSchema:
    name: str
    schema_name: str = "main"
    columns: list[ColumnSchema] = field(default_factory=list)
    row_count: Optional[int] = None

    @property
    def full_name(self) -> str:
        return f"{self.schema_name}.{self.name}" if self.schema_name else self.name

@dataclass
class DatabaseSchema:
    database_name: str
    tables: list[TableSchema] = field(default_factory=list)

    def to_compact_string(self) -> str:
        # Produces: "table_name (col1 TYPE, col2 TYPE, ...) [N rows]"
        # Format designed to minimize tokens while preserving structure
```

### 2. DuckDB Introspection (database.py)

Uses DuckDB's `INFORMATION_SCHEMA.COLUMNS` and `INFORMATION_SCHEMA.TABLE_CONSTRAINTS` / `KEY_COLUMN_USAGE` for PK/FK detection.

**Schema cache**: stored in `self._schema: Optional[DatabaseSchema]` — cleared on table load/remove.

### 3. Azure SQL Server Introspection (database_azure.py)

Uses `INFORMATION_SCHEMA.COLUMNS` for column listing, `sys.partitions` for approximate row counts (faster than `COUNT(*)`):
```sql
SELECT t.name, SUM(p.rows)
FROM sys.tables t
INNER JOIN sys.partitions p ON t.object_id = p.object_id
WHERE p.index_id IN (0, 1)
GROUP BY t.name
```
Column details from `INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME = %s ORDER BY ORDINAL_POSITION`.

**Column naming special case**: Azure Ipswich database has prefixed column names like `access.fan_id`. `AzureSQLDatabaseService` preserves these with dots. `SchemaAnalyzer` in `learning_store.py` detects >50% prefixed columns and injects hint: "ALWAYS use [brackets] around column names: `SELECT [access.fan_id] FROM access`"

**PK detection**: simple heuristic — column name ending in `.id` treated as primary key (e.g., `access.fan_id.lower().endswith('.id') == True`).

### 4. PostgreSQL Introspection (database_pg.py)

Uses `information_schema.columns WHERE table_schema = 'public'` ordered by `ordinal_position`. Row counts from `pg_class.reltuples::bigint` (approximate, instant — avoids `COUNT(*)` scan). PK detection: simple heuristic — `col_name.lower() == 'id'`.

### 5. Schema API Endpoints (routes.py)

```python
GET /database/schema
# Returns full schema as nested JSON with columns, types, pk/fk flags

GET /database/info
# Returns table list with row counts

GET /database/tables
# Returns loaded table names (DuckDB only)

POST /database/refresh-schema
# Forces schema refresh: db_service.get_schema(refresh=True)
```

---

## Integration Points

**LLM prompt injection** (llm.py):
```python
schema = db_service.get_schema()
sample_data = db_service.get_all_samples_for_prompt(limit_per_table=3)
# schema.to_compact_string() + sample_data → injected into Claude system prompt
```

**SchemaAnalyzer** (learning_store.py): reads schema to detect column naming patterns, relationships, and datetime columns; generates SQL hints for LLM.

---

## ### db-chat-nl-master Implementation

- Schema used as LLM context at every request (not cached across requests — fetched fresh per `stream_chat()` call)
- `get_all_samples_for_prompt(limit_per_table=3)` — 3 sample rows per table injected alongside schema
- Azure SQL Server schema required bracket notation detection due to `access.fan_id`-style column names in Ipswich fan database
