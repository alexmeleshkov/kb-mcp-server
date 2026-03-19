"""
Chat service orchestrating the conversation flow.
Manages conversation state and coordinates between LLM and database services.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from ..core.logging import get_logger
from ..schemas.chat import (
    ChatMessage,
    ChatResponse,
    ConversationHistory,
    MessageRole,
    QueryResult,
)
from .database import DatabaseService
from .llm import LLMError, LLMService

logger = get_logger(__name__)


class ChatService:
    """
    Orchestrates the chat functionality.

    Manages conversations, coordinates between LLM and database services,
    and handles the complete query flow.
    """

    def __init__(
        self,
        database_service: DatabaseService,
        llm_service: LLMService
    ) -> None:
        """
        Initialize the chat service.

        Args:
            database_service: Database service instance
            llm_service: LLM service instance
        """
        self._db = database_service
        self._llm = llm_service
        self._conversations: dict[UUID, ConversationHistory] = {}

    def get_or_create_conversation(
        self,
        conversation_id: Optional[UUID] = None
    ) -> ConversationHistory:
        """
        Get existing conversation or create a new one.

        Args:
            conversation_id: Optional existing conversation ID

        Returns:
            ConversationHistory object
        """
        if conversation_id and conversation_id in self._conversations:
            return self._conversations[conversation_id]

        new_id = conversation_id or uuid4()
        conversation = ConversationHistory(conversation_id=new_id)
        self._conversations[new_id] = conversation

        logger.info(f"Created new conversation: {new_id}")

        return conversation

    def process_message(
        self,
        user_message: str,
        conversation_id: Optional[UUID] = None
    ) -> ChatResponse:
        """
        Process a user message using agentic Tool Use.

        Claude autonomously:
        1. Analyzes the question
        2. Executes SQL queries as needed (with automatic retry on errors)
        3. Returns a natural language answer with results

        Args:
            user_message: User's natural language question
            conversation_id: Optional conversation ID for context

        Returns:
            ChatResponse with the assistant's message
        """
        # Get conversation
        conversation = self.get_or_create_conversation(conversation_id)

        # Create and add user message
        user_msg = ChatMessage(
            role=MessageRole.USER,
            content=user_message,
            timestamp=datetime.utcnow()
        )
        conversation.add_message(user_msg)

        try:
            # Get database schema for context
            schema = self._db.get_schema()

            # Process with agentic Tool Use
            # Claude will autonomously execute queries and handle errors
            final_response, executed_queries = self._llm.process_with_tools(
                user_question=user_message,
                schema=schema,
                execute_sql_func=self._db.execute_query
            )

            # Get the last successful query result for display
            last_query = None
            last_result = None
            for sql, result in executed_queries:
                if result.is_success:
                    last_query = sql
                    last_result = result

            # Format response with query details
            response_content = final_response

            # Add executed queries info
            if executed_queries:
                response_content += "\n\n---\n"
                for i, (sql, result) in enumerate(executed_queries, 1):
                    if len(executed_queries) > 1:
                        response_content += f"\n**Query {i}:**\n"
                    else:
                        response_content += "\n**SQL Query:**\n"
                    response_content += f"```sql\n{sql}\n```\n"

                    if result.is_success:
                        if result.rows:
                            response_content += f"*{result.row_count} rows in {result.execution_time_ms:.0f}ms*\n"
                            response_content += result.to_markdown_table()
                        else:
                            response_content += "*No rows returned*\n"
                    else:
                        response_content += f"*Error: {result.error}*\n"

            # Create assistant message
            assistant_msg = ChatMessage(
                role=MessageRole.ASSISTANT,
                content=response_content,
                sql_query=last_query,
                query_result=last_result,
                timestamp=datetime.utcnow()
            )
            conversation.add_message(assistant_msg)

            return ChatResponse(
                conversation_id=conversation.conversation_id,
                message=assistant_msg
            )

        except LLMError as e:
            logger.error(f"LLM error: {e}")
            return self._create_error_response(
                conversation.conversation_id,
                f"Failed to process your question: {str(e)}"
            )

        except Exception as e:
            logger.error(f"Unexpected error processing message: {e}")
            return self._create_error_response(
                conversation.conversation_id,
                "An unexpected error occurred. Please try again."
            )

    def _format_response(
        self,
        natural_response: str,
        sql_query: str,
        query_result: QueryResult
    ) -> str:
        """Format the complete response with results."""
        parts = [natural_response]

        # Add SQL query in collapsible section
        parts.append(f"\n\n**SQL Query:**\n```sql\n{sql_query}\n```")

        # Add results table
        if query_result.rows:
            parts.append(f"\n**Results** ({query_result.row_count} rows, {query_result.execution_time_ms}ms):\n")
            parts.append(query_result.to_markdown_table())

            if query_result.truncated:
                parts.append("\n\n_Results truncated to limit._")
        else:
            parts.append("\n\n_No results found._")

        return "".join(parts)

    def _format_result_summary(self, query_result: QueryResult) -> str:
        """Create a summary of query results for LLM context."""
        if not query_result.rows:
            return "No results found."

        lines = [f"Returned {query_result.row_count} rows."]
        lines.append(f"Columns: {', '.join(query_result.columns)}")

        # Include first few rows
        max_sample = min(5, len(query_result.rows))
        lines.append(f"\nFirst {max_sample} rows:")

        for row in query_result.rows[:max_sample]:
            row_str = " | ".join(str(cell) if cell is not None else "NULL" for cell in row)
            lines.append(f"  {row_str}")

        return "\n".join(lines)

    def _create_error_response(
        self,
        conversation_id: UUID,
        error_message: str,
        additional_context: str = ""
    ) -> ChatResponse:
        """Create an error response."""
        content = error_message
        if additional_context:
            content += f"\n\n{additional_context}"

        message = ChatMessage(
            role=MessageRole.ASSISTANT,
            content=content,
            timestamp=datetime.utcnow()
        )

        return ChatResponse(
            conversation_id=conversation_id,
            message=message,
            success=False,
            error=error_message
        )

    def get_conversation(self, conversation_id: UUID) -> Optional[ConversationHistory]:
        """Get a conversation by ID."""
        return self._conversations.get(conversation_id)

    def clear_conversation(self, conversation_id: UUID) -> bool:
        """Clear a conversation's history."""
        if conversation_id in self._conversations:
            del self._conversations[conversation_id]
            return True
        return False

    def get_database_info(self) -> dict:
        """Get information about the connected database."""
        schema = self._db.get_schema()

        return {
            "database_name": schema.database_name,
            "table_count": len(schema.tables),
            "tables": [
                {
                    "name": table.full_name,
                    "column_count": len(table.columns),
                    "row_count": table.row_count,
                }
                for table in schema.tables
            ]
        }
