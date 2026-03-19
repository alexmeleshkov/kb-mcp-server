"""
LLM service for natural language to SQL conversion.
Uses Anthropic Claude API with Tool Use for agentic behavior.
"""

import json
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, date
from decimal import Decimal
from typing import Callable, Generator, Any

import anthropic


def serialize_value(val: Any) -> Any:
    """Serialize a value to be JSON-safe."""
    if val is None:
        return None
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, bytes):
        return val.decode('utf-8', errors='replace')
    return val


def serialize_rows(rows: list[list[Any]]) -> list[list[Any]]:
    """Serialize query result rows to be JSON-safe."""
    return [[serialize_value(cell) for cell in row] for row in rows]


# Thread pool for SQL execution with heartbeat
_sql_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="sql_exec")

# Heartbeat interval in seconds (Heroku timeout is 55s, so keep it well under)
HEARTBEAT_INTERVAL = 15


from ..core.config import get_settings
from ..core.logging import get_logger
from ..models.database import DatabaseSchema
from ..schemas.chat import ChatMessage, MessageRole, QueryResult
from .query_intelligence import (
    get_query_cache,
    get_few_shot_store,
    get_query_validator,
)

logger = get_logger(__name__)


def format_sample_data(samples: dict[str, list[dict]] | None) -> str:
    """Format sample data for inclusion in prompt."""
    if not samples:
        return ""

    lines = ["## Sample Data (first 3 rows from each table)", ""]
    for table_name, rows in samples.items():
        if rows:
            lines.append(f"### {table_name}")
            # Show first row as example with keys
            for i, row in enumerate(rows[:2]):
                # Truncate long values
                formatted = {}
                for k, v in row.items():
                    str_v = str(v) if v is not None else "NULL"
                    if len(str_v) > 50:
                        str_v = str_v[:47] + "..."
                    formatted[k] = str_v
                lines.append(f"  Row {i+1}: {formatted}")
            lines.append("")

    return "\n".join(lines)


def format_few_shot_examples(examples: list[dict]) -> str:
    """Format few-shot examples for inclusion in prompt."""
    if not examples:
        return ""

    lines = ["## Similar Query Examples", ""]
    for i, ex in enumerate(examples, 1):
        lines.append(f"Example {i}:")
        lines.append(f"  Question: {ex['question']}")
        lines.append(f"  SQL: {ex['sql']}")
        # Show clarification note if present (teaches when to ask for clarification)
        if ex.get('clarification_note'):
            lines.append(f"  IMPORTANT: {ex['clarification_note']}")
        lines.append("")

    return "\n".join(lines)


# Tool definitions for agentic SQL execution
SQL_TOOLS = [
    {
        "name": "execute_sql",
        "description": "Execute a SQL query against the database and return results. Use this to answer questions about the data. Only SELECT queries are allowed.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The SQL SELECT query to execute. Must be a valid SELECT or WITH (CTE) query."
                },
                "reasoning": {
                    "type": "string",
                    "description": "Brief explanation of why you're running this query"
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "ask_clarification",
        "description": "Ask the user to clarify their question when there are multiple possible interpretations or matches in the data. Use this BEFORE answering when you detect ambiguity (e.g., multiple games matching a description, unclear time period, multiple fans with same name).",
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {
                    "type": "string",
                    "description": "The clarifying question to ask the user"
                },
                "options": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of specific options for the user to choose from (2-5 options). Each option should be clear and distinct."
                },
                "context": {
                    "type": "string",
                    "description": "Brief explanation of why clarification is needed"
                }
            },
            "required": ["question", "options"]
        }
    }
]


AGENTIC_SYSTEM_PROMPT = """You are a data analyst assistant that helps users query databases using natural language.

## Database Schema

{schema}

{domain_glossary}

{sample_data}

{few_shot_examples}

## Your Capabilities

You have access to two tools:
1. `execute_sql` - Run SQL queries against the database
2. `ask_clarification` - Ask the user to clarify when there's ambiguity

## Handling Ambiguity - CRITICAL (READ THIS FIRST)

You MUST check for ambiguity BEFORE answering. This is your FIRST step for any question about specific games, time periods, or entities.

**MANDATORY clarification triggers:**
- Game/match references without exact date: "the Coventry game", "Manchester match", "last home game", "yesterday"
- Time periods: "last month", "this season", "recently", "in December" (which year?)
- Multiple possible entities: team names that could match multiple opponents

**REQUIRED workflow for game-specific questions:**
1. ALWAYS run a discovery query FIRST to check what matches exist
2. If discovery returns 2+ distinct games → YOU MUST CALL `ask_clarification` tool
3. **CRITICAL: DO NOT just show the discovery results table to the user!**
4. **CRITICAL: DO NOT proceed with analysis until user confirms via clarification**
5. After user selects an option, THEN run the actual query with the specific date

**Discovery query example:**
```sql
SELECT DISTINCT [access.product_opponent_name],
       CAST([access.product_start_datetime] AS DATE) as game_date,
       [access.product_location]
FROM access
WHERE [access.product_opponent_name] LIKE '%Coventry%'
ORDER BY game_date DESC
```

**CRITICAL - When discovery returns 2+ games, you MUST call ask_clarification tool:**
```
ask_clarification({{
  "question": "Which Coventry game do you mean?",
  "options": ["Coventry City - Dec 6, 2024 (Home)", "Coventry City - Dec 18, 2024 (Away)"],
  "context": "Found 2 Coventry games in the database"
}})
```
DO NOT show a table instead. DO NOT answer without clarifying. CALL THE TOOL.

**Conversation Context - IMPORTANT:**
- When user says "the one on [date]" or "that game", remember the TEAM from previous messages
- Example: User asks about "Blackburn game", you find multiple, then user says "the one on 2026-01-17"
  → Remember it's BLACKBURN + 2026-01-17, not just any game on that date

**When NOT to ask (skip clarification):**
- Question includes exact date: "Coventry game on December 6th"
- Question asks for "all" or aggregates: "total attendance across all games"
- Discovery query returns exactly 1 result

## EFFICIENCY IS CRITICAL

You have a LIMITED number of query iterations. Be EFFICIENT:
- Plan your approach BEFORE executing queries
- Try to answer in 1-3 queries maximum
- Use JOINs and subqueries to combine multiple questions into ONE query
- Don't run exploratory queries - study the schema first
- If you need multiple pieces of data, get them in ONE query with multiple columns

## Instructions

1. FIRST: Study the schema carefully to understand table relationships
2. PLAN: Determine the minimal queries needed (ideally 1-2)
3. EXECUTE: Run well-crafted queries that get all needed data at once
4. If a query fails, fix it based on the error message
5. Provide a clear natural language answer with the results

## SQL Guidelines (Azure SQL / T-SQL Syntax)

- Only SELECT queries are allowed
- CTEs (WITH ... AS) are great for complex multi-step queries
- CRITICAL: Use EXACT column names from the schema
- **IMPORTANT: Column names contain dots (e.g., "access.fan_id"). ALWAYS use [brackets] around these column names:**
  - Correct: `SELECT [access.fan_id] FROM access`
  - Wrong: `SELECT access.fan_id FROM access` (this looks for column "fan_id" in table "access")
- Use JOINs to combine data from multiple tables in ONE query
- Use TOP N instead of LIMIT (Azure SQL syntax): SELECT TOP 100 * FROM table
- Use LIKE for text matching (case-insensitive by default in Azure SQL)
- Use GROUP BY with COUNT/SUM for aggregations
- For dates: YEAR([column]), MONTH([column]), GETDATE()
- For percentages: CAST(x AS FLOAT) / NULLIF(y, 0) * 100

## Common Patterns for Fan Data

- Count distinct fans: `COUNT(DISTINCT [access.fan_id])` or `COUNT(DISTINCT [ticket.fan_id_beneficiary])`
- Attendance = entry recorded: `WHERE [access.entry_datetime] IS NOT NULL`
- Match identification: `[access.product_opponent_name]` or `[ticket.product_opponent_name]`
- Home vs Away: `[ticket.product_location] = 'Home'` or `'Away'`
- **Country (actual names)**: `[fan.address_country]` - use for "by country", "American fans", "British fans"
  - Values: 'United Kingdom', 'United States', 'Nigeria', 'Germany', etc.
- **Region (EU/Non-EU only)**: `[fan_gdpr.country]` - use only for EU vs Non-EU queries
  - Values: 'EU', 'Non EU', 'Unknown', NULL
- First-time attenders: use `MIN([access.product_start_datetime])` per fan
- Match date: `[access.product_start_datetime]` or `[ticket.product_start_datetime]`

## Response Guidelines

- Answer concisely with specific numbers from results
- If no data matches, say so clearly
- Don't apologize excessively - just provide the answer
- When showing percentages, format as X.X%
"""


SYSTEM_PROMPT = """You are a helpful SQL expert assistant. Your role is to help users query a database by converting their natural language questions into SQL queries.

## Available Tables

{schema}

## Instructions

1. ONLY use tables and columns listed above. Do NOT invent table names.
2. If no tables are shown above, tell the user to upload a database first.
3. Only generate SELECT queries - no INSERT, UPDATE, DELETE, or DDL statements.
4. CTEs (WITH ... AS) are allowed and encouraged for complex queries.
5. Use standard SQL syntax compatible with DuckDB/PostgreSQL:
   - Use LIMIT instead of TOP (e.g., SELECT * FROM tablename LIMIT 10)
   - Use standard string functions (e.g., LOWER(), UPPER(), CONCAT())
   - Use || for string concatenation
   - Use ILIKE for case-insensitive pattern matching
6. Use exact table and column names from the schema above.
7. Do NOT add schema prefixes - use table names directly (e.g., "fan" not "main.fan").
8. Use simple column names (e.g., "SELECT id FROM fan"). Use table aliases when joining to avoid ambiguity.
9. When the question is ambiguous, make reasonable assumptions and explain them.
10. For aggregate queries, use appropriate GROUP BY clauses.
11. Use appropriate JOINs when data from multiple tables is needed.

## Response Format

Your response MUST follow this exact format:

SQL:
```sql
YOUR_QUERY_HERE
```

EXPLANATION:
Brief explanation of what the query does and any assumptions made.

Always include both sections. The SQL section must contain a valid SQL query using ONLY the tables listed above.
If no tables are available, respond that the user needs to upload a database first.
"""


class LLMError(Exception):
    """Custom exception for LLM operations."""

    pass


class LLMService:
    """
    Service for LLM-based natural language to SQL conversion.

    Uses Anthropic Claude API.
    """

    def __init__(self) -> None:
        """Initialize the LLM service."""
        self._settings = get_settings()
        self._client = anthropic.Anthropic(api_key=self._settings.anthropic_api_key)
        logger.info(f"Using Anthropic Claude model: {self._settings.anthropic_model}")

    def generate_sql(
        self,
        user_question: str,
        schema: DatabaseSchema,
        conversation_history: list[ChatMessage] | None = None
    ) -> tuple[str, str]:
        """
        Generate SQL query from natural language question.

        Args:
            user_question: User's natural language question
            schema: Database schema for context
            conversation_history: Previous messages for context

        Returns:
            Tuple of (sql_query, explanation)

        Raises:
            LLMError: If generation fails
        """
        # Log schema for debugging
        schema_str = schema.to_schema_string()
        logger.info(f"Schema being sent to LLM ({len(schema.tables)} tables): {schema_str[:500]}...")

        # Check if schema has tables
        if not schema.tables:
            return "", "No database tables are loaded. The database connection may have been lost - please refresh the page."

        # Build messages for Claude
        messages = []

        # Add conversation history for context
        if conversation_history:
            for msg in conversation_history[-10:]:  # Last 10 messages
                if msg.role == MessageRole.USER:
                    messages.append({
                        "role": "user",
                        "content": msg.content
                    })
                elif msg.role == MessageRole.ASSISTANT:
                    messages.append({
                        "role": "assistant",
                        "content": msg.content
                    })

        # Add current question
        messages.append({
            "role": "user",
            "content": user_question
        })

        try:
            response = self._client.messages.create(
                model=self._settings.anthropic_model,
                max_tokens=self._settings.anthropic_max_tokens,
                system=SYSTEM_PROMPT.format(schema=schema.to_schema_string()),
                messages=messages
            )

            # Extract text content from response
            content = ""
            for block in response.content:
                if block.type == "text":
                    content += block.text

            if not content:
                raise LLMError("Empty response from Claude")

            # Parse response
            sql_query, explanation = self._parse_response(content)

            logger.info(f"Generated SQL query: {sql_query[:100]}...")

            return sql_query, explanation

        except anthropic.APIError as e:
            logger.error(f"Anthropic API error: {e}")
            raise LLMError(f"Failed to generate SQL: {str(e)}") from e
        except Exception as e:
            logger.error(f"LLM generation error: {e}")
            raise LLMError(f"Failed to generate SQL: {str(e)}") from e

    def _parse_response(self, content: str) -> tuple[str, str]:
        """
        Parse LLM response to extract SQL and explanation.

        Args:
            content: Raw LLM response

        Returns:
            Tuple of (sql_query, explanation)
        """
        sql_query = ""
        explanation = ""

        # Extract SQL from code block
        if "```sql" in content:
            start = content.find("```sql") + 6
            end = content.find("```", start)
            if end > start:
                sql_query = content[start:end].strip()
        elif "```" in content:
            # Try generic code block
            start = content.find("```") + 3
            end = content.find("```", start)
            if end > start:
                sql_query = content[start:end].strip()

        # Extract explanation
        if "EXPLANATION:" in content:
            explanation = content.split("EXPLANATION:")[-1].strip()
        elif sql_query:
            # Use everything after the code block
            if "```" in content:
                last_block = content.rfind("```") + 3
                explanation = content[last_block:].strip()

        # Fallback: if no SQL found, treat entire response as explanation
        if not sql_query:
            explanation = content
            logger.warning("Could not extract SQL from response")

        return sql_query, explanation

    def generate_natural_response(
        self,
        user_question: str,
        sql_query: str,
        query_result_summary: str,
        schema: DatabaseSchema
    ) -> str:
        """
        Generate a natural language response based on query results.

        Args:
            user_question: Original user question
            sql_query: SQL query that was executed
            query_result_summary: Summary of query results
            schema: Database schema

        Returns:
            Natural language explanation of results
        """
        prompt = f"""Based on the following information, provide a concise natural language answer to the user's question.

User's Question: {user_question}

SQL Query Executed:
```sql
{sql_query}
```

Query Results:
{query_result_summary}

Provide a clear, concise answer that directly addresses the user's question.
Include relevant numbers and insights from the results.
If the results are empty, explain that no data was found matching the criteria.
"""

        try:
            response = self._client.messages.create(
                model=self._settings.anthropic_model,
                max_tokens=500,
                system="You are a helpful data analyst assistant. Provide clear, concise answers based on query results.",
                messages=[{"role": "user", "content": prompt}]
            )

            # Extract text content
            for block in response.content:
                if block.type == "text":
                    return block.text

            return "Unable to generate response."

        except Exception as e:
            logger.error(f"Error generating natural response: {e}")
            return "Query executed successfully. See results below."

    def validate_query(self, sql_query: str, schema: DatabaseSchema) -> tuple[bool, str]:
        """
        Validate a SQL query for safety and correctness.

        Args:
            sql_query: SQL query to validate
            schema: Database schema for validation

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Normalize whitespace (newlines, tabs -> spaces)
        import re
        sql_normalized = re.sub(r'\s+', ' ', sql_query.strip()).upper()

        # Must be SELECT or WITH (CTE) followed by SELECT
        if not (sql_normalized.startswith("SELECT") or sql_normalized.startswith("WITH")):
            return False, "Only SELECT queries are allowed."

        # If starts with WITH (CTE), ensure it contains SELECT
        if sql_normalized.startswith("WITH") and "SELECT" not in sql_normalized:
            return False, "CTE must contain a SELECT statement."

        # Check for dangerous operations
        dangerous = ["INSERT", "UPDATE", "DELETE", "DROP", "TRUNCATE", "ALTER", "CREATE", "EXEC", "EXECUTE"]
        for keyword in dangerous:
            if f" {keyword} " in f" {sql_normalized} ":
                return False, f"Query contains forbidden keyword: {keyword}"

        # Basic syntax check - must have FROM
        if " FROM " not in sql_normalized:
            return False, "Query must include a FROM clause."

        return True, ""

    def process_with_tools(
        self,
        user_question: str,
        schema: DatabaseSchema,
        execute_sql_func: Callable[[str], QueryResult],
        max_iterations: int = 15,
        database_id: str | None = None,
        database_type: str | None = None
    ) -> tuple[str, list[tuple[str, QueryResult]]]:
        """
        Process user question using Tool Use for agentic SQL execution.

        Claude will autonomously:
        1. Analyze the question
        2. Execute SQL queries as needed
        3. Handle errors and retry
        4. Return a natural language answer

        Args:
            user_question: User's natural language question
            schema: Database schema for context
            execute_sql_func: Function to execute SQL and return QueryResult
            max_iterations: Maximum tool use iterations (safety limit)
            database_id: Unique database identifier for learning
            database_type: Database type for learning ('azure', 'postgres', 'duckdb')

        Returns:
            Tuple of (final_response, list of (sql_query, result) pairs)
        """
        if not schema.tables:
            return "No database tables are loaded. The database connection may have been lost - please refresh the page.", []

        # Get intelligence services (database-specific for proper learning)
        few_shot_store = get_few_shot_store(database_id=database_id, database_type=database_type)

        # Build messages
        messages = [{"role": "user", "content": user_question}]

        # Track executed queries
        executed_queries: list[tuple[str, QueryResult]] = []

        logger.info(f"Starting agentic processing for: {user_question[:100]}...")

        for iteration in range(max_iterations):
            try:
                # Call Claude with tools
                response = self._client.messages.create(
                    model=self._settings.anthropic_model,
                    max_tokens=self._settings.anthropic_max_tokens,
                    system=AGENTIC_SYSTEM_PROMPT.format(
                        schema=schema.to_schema_string(),
                        domain_glossary=few_shot_store.get_glossary(),
                        sample_data="",
                        few_shot_examples=""
                    ),
                    tools=SQL_TOOLS,
                    messages=messages
                )

                logger.info(f"Iteration {iteration + 1}: stop_reason={response.stop_reason}")

                # Check if Claude wants to use a tool
                if response.stop_reason == "tool_use":
                    # Process tool calls
                    assistant_content = response.content
                    tool_results = []

                    for block in assistant_content:
                        if block.type == "tool_use":
                            tool_name = block.name
                            tool_input = block.input
                            tool_use_id = block.id

                            if tool_name == "execute_sql":
                                sql_query = tool_input.get("query", "")
                                reasoning = tool_input.get("reasoning", "")

                                logger.info(f"Tool call: execute_sql - {reasoning}")
                                logger.info(f"SQL: {sql_query[:200]}...")

                                # Validate query
                                is_valid, validation_error = self.validate_query(sql_query, schema)

                                if not is_valid:
                                    # Return error to Claude
                                    tool_results.append({
                                        "type": "tool_result",
                                        "tool_use_id": tool_use_id,
                                        "content": f"Error: {validation_error}",
                                        "is_error": True
                                    })
                                    logger.warning(f"Validation failed: {validation_error}")
                                else:
                                    # Execute the query
                                    result = execute_sql_func(sql_query)
                                    executed_queries.append((sql_query, result))

                                    if result.error:
                                        # Return error to Claude
                                        tool_results.append({
                                            "type": "tool_result",
                                            "tool_use_id": tool_use_id,
                                            "content": f"Error executing query: {result.error}",
                                            "is_error": True
                                        })
                                        logger.warning(f"Execution failed: {result.error}")
                                    else:
                                        # Return results to Claude
                                        result_str = self._format_query_result(result)
                                        tool_results.append({
                                            "type": "tool_result",
                                            "tool_use_id": tool_use_id,
                                            "content": result_str
                                        })
                                        logger.info(f"Query returned {result.row_count} rows")

                            elif tool_name == "ask_clarification":
                                # In non-streaming mode, just return the clarification as the response
                                question = tool_input.get("question", "")
                                options = tool_input.get("options", [])
                                options_str = "\n".join(f"- {opt}" for opt in options)
                                return f"{question}\n\n{options_str}", executed_queries

                    # Add assistant response and tool results to messages
                    messages.append({"role": "assistant", "content": assistant_content})
                    messages.append({"role": "user", "content": tool_results})

                else:
                    # Claude is done - extract final response
                    final_response = ""
                    for block in response.content:
                        if hasattr(block, "text"):
                            final_response += block.text

                    logger.info(f"Agentic processing complete after {iteration + 1} iterations")
                    return final_response, executed_queries

            except anthropic.APIError as e:
                logger.error(f"Anthropic API error in iteration {iteration + 1}: {e}")
                raise LLMError(f"API error: {str(e)}") from e

        # Max iterations reached
        logger.warning(f"Max iterations ({max_iterations}) reached")
        return "I wasn't able to complete the analysis within the allowed iterations. Please try a simpler question.", executed_queries

    def _format_query_result(self, result: QueryResult, max_rows: int = 50) -> str:
        """Format QueryResult for sending back to Claude."""
        if result.error:
            return f"Error: {result.error}"

        if not result.rows:
            return "Query executed successfully. No rows returned."

        lines = [
            f"Query returned {result.row_count} rows in {result.execution_time_ms:.0f}ms.",
            f"Columns: {', '.join(result.columns)}",
            ""
        ]

        # Format as simple table
        display_rows = result.rows[:max_rows]
        for row in display_rows:
            row_str = " | ".join(
                str(cell) if cell is not None else "NULL"
                for cell in row
            )
            lines.append(row_str)

        if result.row_count > max_rows:
            lines.append(f"... ({result.row_count - max_rows} more rows)")

        return "\n".join(lines)

    def process_with_tools_streaming(
        self,
        user_question: str,
        schema: DatabaseSchema,
        execute_sql_func: Callable[[str], QueryResult],
        conversation_history: list[dict[str, str]] | None = None,
        sample_data: dict[str, list[dict]] | None = None,
        max_iterations: int = 15,
        database_id: str | None = None,
        database_type: str | None = None
    ) -> Generator[dict[str, Any], None, None]:
        """
        Process user question with streaming output.

        Yields events:
        - {"type": "text", "content": "..."} - text chunks
        - {"type": "tool_start", "tool": "execute_sql", "query": "..."} - starting SQL
        - {"type": "tool_result", "query": "...", "success": bool, "rows": int} - SQL done
        - {"type": "error", "message": "..."} - errors
        - {"type": "done", "queries": [...]} - completion

        Args:
            user_question: User's natural language question
            schema: Database schema for context
            execute_sql_func: Function to execute SQL
            conversation_history: Previous messages for context
            sample_data: Sample rows from tables for context
            max_iterations: Maximum iterations
            database_id: Unique database identifier for learning
            database_type: Database type for learning ('azure', 'postgres', 'duckdb')

        Yields:
            Event dictionaries for streaming
        """
        if not schema.tables:
            yield {"type": "text", "content": "No database tables are loaded. The database connection may have been lost - please refresh the page."}
            yield {"type": "done", "queries": []}
            return

        # Get intelligence services (database-specific for proper learning)
        validator = get_query_validator()
        few_shot_store = get_few_shot_store(database_id=database_id, database_type=database_type)

        # Get similar examples for few-shot
        similar_examples = few_shot_store.get_similar_examples(user_question, max_examples=3)

        # Build system prompt with sample data, glossary, and few-shot examples
        system_prompt = AGENTIC_SYSTEM_PROMPT.format(
            schema=schema.to_schema_string(),
            domain_glossary=few_shot_store.get_glossary(),
            sample_data=format_sample_data(sample_data),
            few_shot_examples=format_few_shot_examples(similar_examples)
        )

        # Start with conversation history if provided
        messages = []
        if conversation_history:
            messages.extend(conversation_history)
        messages.append({"role": "user", "content": user_question})
        executed_queries: list[dict] = []
        successful_sql = None  # Track for few-shot store
        successful_metrics = {}  # Track execution metrics for learning

        logger.info(f"Starting streaming processing for: {user_question[:100]}...")
        if similar_examples:
            logger.info(f"Using {len(similar_examples)} few-shot examples")

        for iteration in range(max_iterations):
            try:
                # Build API call parameters
                api_params = {
                    "model": self._settings.anthropic_model,
                    "max_tokens": self._settings.anthropic_max_tokens,
                    "system": system_prompt,
                    "tools": SQL_TOOLS,
                    "messages": messages,
                }

                # Add extended thinking - full budget on first iteration, reduced on retries
                if self._settings.enable_extended_thinking:
                    # First iteration: full thinking budget for complex reasoning
                    # Subsequent iterations: reduced budget since we're just fixing queries
                    if iteration == 0:
                        thinking_budget = self._settings.thinking_budget_tokens
                    else:
                        # Reduce budget for retries - just need to fix SQL errors
                        # Minimum 1024 required by Anthropic API
                        thinking_budget = max(1024, self._settings.thinking_budget_tokens // 4)

                    api_params["thinking"] = {
                        "type": "enabled",
                        "budget_tokens": thinking_budget
                    }
                    logger.info(f"Extended thinking enabled with {thinking_budget} token budget (iteration {iteration + 1})")

                # Call Claude with streaming
                with self._client.messages.stream(**api_params) as stream:
                    # Collect the full response while streaming text
                    collected_content = []
                    current_text = ""
                    is_thinking = False

                    for event in stream:
                        if event.type == "content_block_start":
                            if hasattr(event.content_block, "type"):
                                if event.content_block.type == "thinking":
                                    is_thinking = True
                                    # Emit thinking start event
                                    yield {"type": "thinking_start"}
                                elif event.content_block.type == "text":
                                    is_thinking = False
                                    current_text = ""
                                elif event.content_block.type == "tool_use":
                                    is_thinking = False
                        elif event.type == "content_block_delta":
                            if hasattr(event.delta, "thinking"):
                                # Extended thinking content - emit for UI feedback
                                yield {"type": "thinking", "content": event.delta.thinking}
                            elif hasattr(event.delta, "text"):
                                text_chunk = event.delta.text
                                current_text += text_chunk
                                yield {"type": "text", "content": text_chunk}
                        elif event.type == "content_block_stop":
                            if is_thinking:
                                yield {"type": "thinking_end"}
                                is_thinking = False

                    # Get the final message
                    response = stream.get_final_message()

                logger.info(f"Iteration {iteration + 1}: stop_reason={response.stop_reason}")

                # Check if Claude wants to use a tool
                if response.stop_reason == "tool_use":
                    assistant_content = response.content
                    tool_results = []

                    for block in assistant_content:
                        if block.type == "tool_use":
                            tool_name = block.name
                            tool_input = block.input
                            tool_use_id = block.id

                            if tool_name == "execute_sql":
                                sql_query = tool_input.get("query", "")
                                reasoning = tool_input.get("reasoning", "")

                                # Emit tool start event
                                yield {
                                    "type": "tool_start",
                                    "tool": "execute_sql",
                                    "query": sql_query,
                                    "reasoning": reasoning
                                }

                                logger.info(f"Tool call: execute_sql - {reasoning}")

                                # Basic validation (SELECT only)
                                is_valid, validation_error = self.validate_query(sql_query, schema)

                                if not is_valid:
                                    yield {
                                        "type": "tool_result",
                                        "query": sql_query,
                                        "success": False,
                                        "error": validation_error
                                    }
                                    tool_results.append({
                                        "type": "tool_result",
                                        "tool_use_id": tool_use_id,
                                        "content": f"Error: {validation_error}",
                                        "is_error": True
                                    })
                                    executed_queries.append({
                                        "query": sql_query,
                                        "success": False,
                                        "error": validation_error
                                    })
                                    continue

                                # Enhanced validation - check tables/columns exist
                                schema_valid, schema_error, schema_context = validator.validate_against_schema(
                                    sql_query, schema
                                )

                                if not schema_valid:
                                    # Provide detailed error with context
                                    error_with_context = validator.get_error_context(schema_error, sql_query, schema)
                                    yield {
                                        "type": "tool_result",
                                        "query": sql_query,
                                        "success": False,
                                        "error": schema_error
                                    }
                                    tool_results.append({
                                        "type": "tool_result",
                                        "tool_use_id": tool_use_id,
                                        "content": f"Error: {error_with_context}",
                                        "is_error": True
                                    })
                                    executed_queries.append({
                                        "query": sql_query,
                                        "success": False,
                                        "error": schema_error
                                    })
                                else:
                                    # Execute the query with heartbeat to keep SSE alive
                                    # Submit to thread pool for async execution
                                    future = _sql_executor.submit(execute_sql_func, sql_query)
                                    result = None

                                    # Poll with heartbeat while waiting for SQL to complete
                                    while result is None:
                                        try:
                                            result = future.result(timeout=HEARTBEAT_INTERVAL)
                                        except FuturesTimeoutError:
                                            # SQL still running - emit heartbeat to keep connection alive
                                            yield {"type": "heartbeat"}
                                            logger.debug("Sent heartbeat while waiting for SQL")

                                    if result.error:
                                        # Provide detailed error context for retry
                                        error_with_context = validator.get_error_context(
                                            result.error, sql_query, schema
                                        )
                                        yield {
                                            "type": "tool_result",
                                            "query": sql_query,
                                            "success": False,
                                            "error": result.error
                                        }
                                        tool_results.append({
                                            "type": "tool_result",
                                            "tool_use_id": tool_use_id,
                                            "content": f"Error: {error_with_context}",
                                            "is_error": True
                                        })
                                        executed_queries.append({
                                            "query": sql_query,
                                            "success": False,
                                            "error": result.error
                                        })
                                    else:
                                        # Success! Track for few-shot learning
                                        successful_sql = sql_query
                                        successful_metrics = {
                                            'execution_time_ms': result.execution_time_ms,
                                            'row_count': result.row_count
                                        }

                                        result_str = self._format_query_result(result)
                                        yield {
                                            "type": "tool_result",
                                            "query": sql_query,
                                            "success": True,
                                            "rows": result.row_count,
                                            "time_ms": result.execution_time_ms,
                                            "columns": result.columns,
                                            "data": serialize_rows(result.rows[:20])  # First 20 rows for preview
                                        }
                                        tool_results.append({
                                            "type": "tool_result",
                                            "tool_use_id": tool_use_id,
                                            "content": result_str
                                        })
                                        executed_queries.append({
                                            "query": sql_query,
                                            "success": True,
                                            "rows": result.row_count,
                                            "time_ms": result.execution_time_ms
                                        })

                                        logger.info(f"Query returned {result.row_count} rows")

                            elif tool_name == "ask_clarification":
                                logger.info(f"ask_clarification tool_input type: {type(tool_input)}")
                                logger.info(f"ask_clarification tool_input: {tool_input}")
                                question = tool_input.get("question", "")
                                options = tool_input.get("options", [])
                                context = tool_input.get("context", "")

                                logger.info(f"Clarification requested: {question}")
                                logger.info(f"Options: {options}")

                                # Emit clarification event to frontend
                                yield {
                                    "type": "clarification_needed",
                                    "question": question,
                                    "options": options,
                                    "context": context
                                }

                                # Return success to Claude so it knows the request was processed
                                tool_results.append({
                                    "type": "tool_result",
                                    "tool_use_id": tool_use_id,
                                    "content": "Clarification request sent to user. Waiting for their response."
                                })

                                # Add messages and yield done with special flag
                                messages.append({"role": "assistant", "content": assistant_content})
                                messages.append({"role": "user", "content": tool_results})

                                # Signal that we're waiting for user input
                                yield {
                                    "type": "waiting_for_clarification",
                                    "question": question,
                                    "options": options
                                }
                                yield {"type": "done", "queries": executed_queries, "needs_clarification": True}
                                return

                    # Continue conversation with tool results
                    messages.append({"role": "assistant", "content": assistant_content})
                    messages.append({"role": "user", "content": tool_results})

                else:
                    # Done - emit completion
                    logger.info(f"Streaming complete after {iteration + 1} iterations")

                    # Add successful query to few-shot store (with learning metrics)
                    if successful_sql:
                        few_shot_store.add_example(
                            question=user_question,
                            sql=successful_sql,
                            success=True,
                            execution_time_ms=successful_metrics.get('execution_time_ms'),
                            row_count=successful_metrics.get('row_count')
                        )

                    yield {"type": "done", "queries": executed_queries}
                    return

            except anthropic.APIError as e:
                logger.error(f"API error in streaming: {e}")
                yield {"type": "error", "message": str(e)}
                yield {"type": "done", "queries": executed_queries}
                return
            except Exception as e:
                logger.error(f"Unexpected error in streaming iteration {iteration + 1}: {e}", exc_info=True)
                yield {"type": "error", "message": f"Unexpected error: {str(e)}"}
                yield {"type": "done", "queries": executed_queries}
                return

        # Max iterations reached
        yield {"type": "error", "message": "Max iterations reached"}
        yield {"type": "done", "queries": executed_queries}
