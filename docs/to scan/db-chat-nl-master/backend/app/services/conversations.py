"""
Conversation storage service for maintaining chat history.
"""

from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from ..core.logging import get_logger

logger = get_logger(__name__)

# Maximum number of conversations to keep in memory
MAX_CONVERSATIONS = 100

# Maximum messages per conversation
MAX_MESSAGES_PER_CONVERSATION = 50


@dataclass
class ConversationMessage:
    """A single message in a conversation."""
    role: str  # 'user' or 'assistant'
    content: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    # For assistant messages, store executed queries
    executed_queries: list[dict[str, Any]] | None = None


@dataclass
class Conversation:
    """A conversation with message history."""
    id: UUID
    messages: list[ConversationMessage] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def add_message(self, role: str, content: str, executed_queries: list[dict] | None = None) -> None:
        """Add a message to the conversation."""
        self.messages.append(ConversationMessage(
            role=role,
            content=content,
            executed_queries=executed_queries
        ))
        self.updated_at = datetime.utcnow()

        # Trim old messages if too many
        if len(self.messages) > MAX_MESSAGES_PER_CONVERSATION:
            self.messages = self.messages[-MAX_MESSAGES_PER_CONVERSATION:]

    def get_history_for_llm(self, max_messages: int = 20) -> list[dict[str, str]]:
        """
        Get conversation history formatted for the LLM.
        Returns recent messages in Claude API format.
        """
        history = []
        # Get last N messages (excluding the current one which will be added separately)
        recent = self.messages[-max_messages:] if len(self.messages) > max_messages else self.messages

        for msg in recent:
            if msg.role == 'user':
                history.append({"role": "user", "content": msg.content})
            elif msg.role == 'assistant':
                # Include a summary of what was done
                content = msg.content
                if msg.executed_queries:
                    queries_summary = []
                    for q in msg.executed_queries:
                        if q.get('success'):
                            queries_summary.append(f"Executed: {q['query'][:100]}... ({q.get('rows', 0)} rows)")
                        else:
                            queries_summary.append(f"Failed: {q['query'][:50]}... Error: {q.get('error', 'unknown')}")
                    if queries_summary:
                        content += "\n\n[Queries executed: " + "; ".join(queries_summary) + "]"
                history.append({"role": "assistant", "content": content})

        return history


class ConversationStore:
    """
    In-memory conversation storage with LRU eviction.

    Note: This is a simple in-memory store. For production with multiple
    workers, use Redis or a database.
    """

    def __init__(self) -> None:
        self._conversations: OrderedDict[UUID, Conversation] = OrderedDict()
        logger.info("ConversationStore initialized")

    def create_conversation(self) -> Conversation:
        """Create a new conversation."""
        conv_id = uuid4()
        conversation = Conversation(id=conv_id)
        self._conversations[conv_id] = conversation

        # Evict old conversations if at capacity
        self._evict_if_needed()

        logger.info(f"Created conversation {conv_id}")
        return conversation

    def get_conversation(self, conversation_id: UUID) -> Conversation | None:
        """Get a conversation by ID."""
        conv = self._conversations.get(conversation_id)
        if conv:
            # Move to end (most recently used)
            self._conversations.move_to_end(conversation_id)
        return conv

    def get_or_create(self, conversation_id: UUID | None) -> Conversation:
        """Get existing conversation or create a new one."""
        if conversation_id:
            conv = self.get_conversation(conversation_id)
            if conv:
                return conv
        return self.create_conversation()

    def delete_conversation(self, conversation_id: UUID) -> bool:
        """Delete a conversation."""
        if conversation_id in self._conversations:
            del self._conversations[conversation_id]
            logger.info(f"Deleted conversation {conversation_id}")
            return True
        return False

    def _evict_if_needed(self) -> None:
        """Evict oldest conversations if at capacity."""
        while len(self._conversations) > MAX_CONVERSATIONS:
            oldest_id, _ = self._conversations.popitem(last=False)
            logger.info(f"Evicted old conversation {oldest_id}")


# Global conversation store instance
conversation_store = ConversationStore()
