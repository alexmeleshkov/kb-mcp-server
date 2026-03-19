"""
Admin API routes.
Provides admin access to all conversations and users.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Header

from ..services.auth import get_auth_service, AuthService
from ..services.app_data import get_app_data_service, AppDataService

router = APIRouter(prefix="/admin", tags=["admin"])


def get_auth() -> Optional[AuthService]:
    """Get auth service."""
    return get_auth_service()


def get_app_data() -> Optional[AppDataService]:
    """Get app data service."""
    return get_app_data_service()


async def require_admin(
    authorization: str = Header(None),
    auth: Optional[AuthService] = Depends(get_auth)
) -> dict:
    """Dependency that requires admin authentication."""
    if not auth:
        raise HTTPException(status_code=503, detail="Auth service unavailable")

    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(status_code=401, detail="Missing authorization token")

    token = authorization.replace('Bearer ', '')
    user = auth.verify_token(token)

    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    if not user.get('is_admin'):
        raise HTTPException(status_code=403, detail="Admin access required")

    return user


@router.get("/conversations")
async def get_all_conversations(
    limit: int = 200,
    admin_user: dict = Depends(require_admin),
    app_data: Optional[AppDataService] = Depends(get_app_data)
):
    """Get all conversations from all users (admin only)."""
    if not app_data:
        raise HTTPException(status_code=503, detail="Data service unavailable")

    conversations = app_data.get_all_conversations_admin(limit=limit)
    return {"conversations": conversations}


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    admin_user: dict = Depends(require_admin),
    app_data: Optional[AppDataService] = Depends(get_app_data)
):
    """Get a specific conversation with all messages (admin only)."""
    if not app_data:
        raise HTTPException(status_code=503, detail="Data service unavailable")

    conversation = app_data.get_conversation_admin(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return conversation


@router.get("/users")
async def get_all_users(
    admin_user: dict = Depends(require_admin),
    app_data: Optional[AppDataService] = Depends(get_app_data)
):
    """Get all users (admin only)."""
    if not app_data:
        raise HTTPException(status_code=503, detail="Data service unavailable")

    users = app_data.get_all_users()
    return {"users": users}
