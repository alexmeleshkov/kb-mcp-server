"""
Chat-related Pydantic schemas for API request/response validation.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class MessageRole(str, Enum):
    """Chat message role."""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ChatMessage(BaseModel):
    """A single chat message."""

    id: UUID = Field(default_factory=uuid4)
    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    sql_query: Optional[str] = Field(
        default=None,
        description="The SQL query generated for this message (if applicable)"
    )
    query_result: Optional["QueryResult"] = Field(
        default=None,
        description="Query execution result (if applicable)"
    )

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            UUID: lambda v: str(v),
        }


class QueryResult(BaseModel):
    """Result of a SQL query execution."""

    columns: list[str] = Field(description="Column names")
    rows: list[list[Any]] = Field(description="Query result rows")
    row_count: int = Field(description="Total number of rows returned")
    execution_time_ms: float = Field(description="Query execution time in milliseconds")
    truncated: bool = Field(
        default=False,
        description="Whether results were truncated due to size limit"
    )
    error: Optional[str] = Field(
        default=None,
        description="Error message if query failed"
    )

    @property
    def is_success(self) -> bool:
        """Check if query executed successfully."""
        return self.error is None

    def to_markdown_table(self, max_rows: int = 20) -> str:
        """Convert result to markdown table format."""
        if not self.columns or not self.rows:
            return "_No results_"

        # Header
        header = "| " + " | ".join(self.columns) + " |"
        separator = "| " + " | ".join(["---"] * len(self.columns)) + " |"

        # Rows (limit for display)
        display_rows = self.rows[:max_rows]
        row_lines = []
        for row in display_rows:
            formatted_cells = []
            for cell in row:
                if cell is None:
                    formatted_cells.append("NULL")
                else:
                    cell_str = str(cell)
                    # Truncate long cells
                    if len(cell_str) > 50:
                        cell_str = cell_str[:47] + "..."
                    formatted_cells.append(cell_str)
            row_lines.append("| " + " | ".join(formatted_cells) + " |")

        result = "\n".join([header, separator] + row_lines)

        if len(self.rows) > max_rows:
            result += f"\n\n_Showing {max_rows} of {self.row_count} rows_"

        return result


class ChatRequest(BaseModel):
    """Request to send a chat message."""

    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="User's natural language question"
    )
    conversation_id: Optional[UUID] = Field(
        default=None,
        description="Conversation ID for context continuity"
    )


class ChatResponse(BaseModel):
    """Response from the chat endpoint."""

    conversation_id: UUID = Field(description="Conversation identifier")
    message: ChatMessage = Field(description="Assistant's response message")
    success: bool = Field(default=True)
    error: Optional[str] = Field(default=None)
    task_id: Optional[UUID] = Field(default=None, description="Background task ID for async queries")
    is_async: bool = Field(default=False, description="Whether query is running in background")


class TaskStatusResponse(BaseModel):
    """Response for task status check."""

    task_id: UUID
    status: str = Field(description="pending, running, completed, or failed")
    progress: int = Field(default=0, description="Progress 0-100")
    result: Optional[ChatResponse] = Field(default=None, description="Result when completed")
    error: Optional[str] = Field(default=None)


class ConversationHistory(BaseModel):
    """Full conversation history."""

    conversation_id: UUID
    messages: list[ChatMessage] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    def add_message(self, message: ChatMessage) -> None:
        """Add a message to the conversation."""
        self.messages.append(message)
        self.updated_at = datetime.utcnow()

    def get_context_messages(self, max_messages: int = 10) -> list[ChatMessage]:
        """Get recent messages for LLM context."""
        return self.messages[-max_messages:]


# Update forward reference
ChatMessage.model_rebuild()
