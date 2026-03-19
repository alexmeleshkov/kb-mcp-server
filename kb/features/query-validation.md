# Query Validation

**uses**: [[fastapi]], [[duckdb]], [[postgresql]], [[azure-sql]], [[anthropic-claude]]

---

## Overview

SELECT-only enforcement and schema-based pre-validation across all three database backends. Prevents data modification by blocklisting DML/DDL keywords. A secondary schema validator in `query_intelligence.py` checks referenced tables/columns against the known schema before execution, providing Claude with error context for retry.

**Key characteristics**:
- `validate_query()` defined on `BaseDatabaseService` — shared by all three DB implementations
- Blocks: INSERT, UPDATE, DELETE, DROP, TRUNCATE, ALTER, CREATE, EXEC, EXECUTE, GRANT, REVOKE
- Allows SELECT and WITH (CTE prefix, must contain SELECT)
- `QueryValidator` in `query_intelligence.py` additionally checks table/column existence
- Schema validation is non-blocking for column issues (≤3 unknown columns), blocking for unknown tables

---

## File Structure

```
backend/app/
  services/
    database_base.py       # BaseDatabaseService.validate_query() — shared enforcement
    database.py            # DuckDB — calls validate_query() before execute_query()
    database_azure.py      # Azure SQL — calls validate_query() + dialect conversion
    database_pg.py         # PostgreSQL — calls validate_query() before execute_query()
    query_intelligence.py  # QueryValidator — schema-based pre-validation
```

---

## Implementation Patterns

### 1. BaseDatabaseService.validate_query() (database_base.py)

```python
def validate_query(self, sql: str) -> tuple[bool, Optional[str]]:
    sql_upper = sql.strip().upper()

    # Allow SELECT or WITH (CTE)
    if not (sql_upper.startswith("SELECT") or sql_upper.startswith("WITH")):
        return False, "Only SELECT queries are allowed."

    # CTE must contain SELECT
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
```

The keyword check uses `f" {keyword} "` padding to avoid false positives (e.g., a column named "creator" would not match "CREATE").

### 2. QueryValidator (query_intelligence.py)

**Table existence check** — blocks execution:
```python
referenced_tables = self.extract_table_names(sql)  # FROM + JOIN clauses
missing_tables = referenced_tables - available_tables
if missing_tables:
    return (False, f"Table(s) not found: {', '.join(missing_tables)}...", context)
```

**Column check** — warning only (non-blocking for ≤3 unknown columns):
```python
potentially_missing = referenced_columns - all_available_columns - available_tables
potentially_missing -= sql_functions  # Remove known SQL functions (COUNT, AVG, etc.)
if potentially_missing and len(potentially_missing) <= 3:
    # Return (True, "", context_with_column_suggestions)
    # Let DB give precise error rather than blocking
```

**`get_error_context(error, sql, schema)`**: when Claude's SQL fails, generates a structured error message with available tables/columns and "did you mean" suggestions for column typos.

### 3. Azure SQL Dialect Conversion (database_azure.py — `_convert_sql_syntax()`)

Before sending to Azure SQL Server, converts DuckDB/PostgreSQL syntax:
- `LIMIT N` → `SELECT TOP N` (regex replaces trailing `LIMIT N`, inserts `TOP N` after `SELECT` or `SELECT DISTINCT`)
- `ILIKE` → `LIKE` (SQL Server is case-insensitive by default — collation handles it)
- `true`/`false` → `1`/`0` (T-SQL uses integer literals for booleans)
- PostgreSQL `::type` casts: not explicitly converted — Claude is guided away from PostgreSQL-specific syntax by schema hints

**Note**: `database.py` (DuckDB) implements `validate_query()` inline (duplicated from `BaseDatabaseService`) — it was written before the ABC pattern was introduced. The canonical version is in `database_base.py`.

---

## Error Handling

- `validate_query()` returns `(False, error_message)` — caller raises HTTP 400 or returns tool_result error to Claude
- Claude receives the error in `tool_result` event and can generate a corrected query
- `QueryValidator.get_error_context()` provides schema hint to help Claude self-correct

---

## ### db-chat-nl-master Implementation

- Validation applied inside `execute_sql` tool handler in `llm.py` — Claude never sees raw DB errors directly; they're wrapped as `tool_result` with `success=false`
- No SQL injection concern beyond keyword blocklist since all queries come from Claude (not directly from users)
- Azure dialect conversion in `database_azure.py._convert_to_mssql_syntax()` handles the Ipswich production database
