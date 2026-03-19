"""
Conversation and chat history API routes.
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Optional

from ..services.app_data import get_app_data_service, AppDataService
from .auth_routes import get_current_user

router = APIRouter(prefix="/conversations", tags=["Conversations"])


# ============ Request/Response Models ============

class CreateConversationRequest(BaseModel):
    title: Optional[str] = "New Chat"


class UpdateConversationRequest(BaseModel):
    title: str


class MessageModel(BaseModel):
    id: str
    role: str
    content: str
    created_at: str
    metadata: Optional[dict] = None


class ConversationModel(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str


class ConversationWithMessages(ConversationModel):
    messages: List[MessageModel] = []


class ConversationListResponse(BaseModel):
    conversations: List[ConversationModel]


class MessageResponse(BaseModel):
    message: str


# ============ Dependencies ============

def get_app_data() -> Optional[AppDataService]:
    """Dependency to get app data service."""
    return get_app_data_service()


# ============ Routes ============

@router.get("", response_model=ConversationListResponse)
async def list_conversations(
    current_user: dict = Depends(get_current_user),
    app_data: Optional[AppDataService] = Depends(get_app_data)
):
    """
    Get all conversations for the current user.
    Sorted by most recently updated.
    """
    if not app_data:
        raise HTTPException(status_code=503, detail="Data service unavailable")

    conversations = app_data.get_conversations(current_user['id'])

    return ConversationListResponse(
        conversations=[
            ConversationModel(
                id=str(c['id']),
                title=c['title'],
                created_at=c['created_at'],
                updated_at=c['updated_at']
            )
            for c in conversations
        ]
    )


@router.post("", response_model=ConversationModel)
async def create_conversation(
    request: CreateConversationRequest,
    current_user: dict = Depends(get_current_user),
    app_data: Optional[AppDataService] = Depends(get_app_data)
):
    """
    Create a new conversation.
    """
    if not app_data:
        raise HTTPException(status_code=503, detail="Data service unavailable")

    conversation = app_data.create_conversation(
        user_id=current_user['id'],
        title=request.title or "New Chat"
    )

    if not conversation:
        raise HTTPException(status_code=500, detail="Failed to create conversation")

    return ConversationModel(
        id=str(conversation['id']),
        title=conversation['title'],
        created_at=conversation['created_at'],
        updated_at=conversation.get('updated_at', conversation['created_at'])
    )


@router.get("/{conversation_id}", response_model=ConversationWithMessages)
async def get_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
    app_data: Optional[AppDataService] = Depends(get_app_data)
):
    """
    Get a specific conversation with all messages.
    """
    if not app_data:
        raise HTTPException(status_code=503, detail="Data service unavailable")

    conversation = app_data.get_conversation(conversation_id, current_user['id'])

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return ConversationWithMessages(
        id=str(conversation['id']),
        title=conversation['title'],
        created_at=conversation['created_at'],
        updated_at=conversation['updated_at'],
        messages=[
            MessageModel(
                id=str(m['id']),
                role=m['role'],
                content=m['content'],
                created_at=m['created_at'],
                metadata=m.get('metadata')
            )
            for m in conversation.get('messages', [])
        ]
    )


@router.patch("/{conversation_id}", response_model=MessageResponse)
async def update_conversation(
    conversation_id: str,
    request: UpdateConversationRequest,
    current_user: dict = Depends(get_current_user),
    app_data: Optional[AppDataService] = Depends(get_app_data)
):
    """
    Update conversation title.
    """
    if not app_data:
        raise HTTPException(status_code=503, detail="Data service unavailable")

    success = app_data.update_conversation_title(
        conversation_id=conversation_id,
        user_id=current_user['id'],
        title=request.title
    )

    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return MessageResponse(message="Conversation updated")


@router.delete("/{conversation_id}", response_model=MessageResponse)
async def delete_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
    app_data: Optional[AppDataService] = Depends(get_app_data)
):
    """
    Delete a conversation and all its messages.
    """
    if not app_data:
        raise HTTPException(status_code=503, detail="Data service unavailable")

    success = app_data.delete_conversation(conversation_id, current_user['id'])

    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return MessageResponse(message="Conversation deleted")


@router.get("/{conversation_id}/messages", response_model=List[MessageModel])
async def get_messages(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
    app_data: Optional[AppDataService] = Depends(get_app_data)
):
    """
    Get all messages for a conversation.
    """
    if not app_data:
        raise HTTPException(status_code=503, detail="Data service unavailable")

    # Verify user owns this conversation
    conversation = app_data.get_conversation(conversation_id, current_user['id'])
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    messages = app_data.get_messages(conversation_id)

    return [
        MessageModel(
            id=str(m['id']),
            role=m['role'],
            content=m['content'],
            created_at=m['created_at'],
            metadata=m.get('metadata')
        )
        for m in messages
    ]
