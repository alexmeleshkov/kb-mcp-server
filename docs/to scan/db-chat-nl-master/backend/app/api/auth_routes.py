"""
Authentication API routes using JWT auth.
"""

from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel, EmailStr
from typing import Optional

from ..services.auth import get_auth_service, AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ============ Request/Response Models ============

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    user: dict
    access_token: str


class UserResponse(BaseModel):
    id: str
    email: str
    is_admin: bool = False


class MessageResponse(BaseModel):
    message: str


# ============ Dependencies ============

def get_auth() -> Optional[AuthService]:
    """Dependency to get auth service."""
    return get_auth_service()


async def get_current_user(
    authorization: Optional[str] = Header(None),
    auth: Optional[AuthService] = Depends(get_auth)
) -> dict:
    """
    Dependency to get current authenticated user from JWT token.
    """
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header required")

    # Extract token from "Bearer <token>" format
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(status_code=401, detail="Invalid authorization header format")

    token = parts[1]

    # Verify token
    if not auth:
        raise HTTPException(status_code=503, detail="Authentication service unavailable")

    payload = auth.verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    return {
        'id': payload['user_id'],
        'email': payload['email'],
        'is_admin': payload.get('is_admin', False)
    }


# ============ Routes ============

@router.post("/register", response_model=AuthResponse)
async def register(
    request: RegisterRequest,
    auth: Optional[AuthService] = Depends(get_auth)
):
    """
    Register a new user.
    """
    if not auth:
        raise HTTPException(status_code=503, detail="Authentication service unavailable")

    result = auth.register(request.email, request.password)

    if 'error' in result:
        raise HTTPException(status_code=400, detail=result['error'])

    return AuthResponse(
        user=result['user'],
        access_token=result['token']
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    request: LoginRequest,
    auth: Optional[AuthService] = Depends(get_auth)
):
    """
    Login with email and password.
    Returns JWT token for subsequent requests.
    """
    if not auth:
        raise HTTPException(status_code=503, detail="Authentication service unavailable")

    result = auth.login(request.email, request.password)

    if 'error' in result:
        raise HTTPException(status_code=401, detail=result['error'])

    return AuthResponse(
        user=result['user'],
        access_token=result['token']
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    current_user: dict = Depends(get_current_user)
):
    """
    Logout current user.
    Note: JWTs are stateless, frontend should remove token from storage.
    """
    return MessageResponse(message="Logged out successfully")


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: dict = Depends(get_current_user)
):
    """
    Get current authenticated user info.
    """
    return UserResponse(
        id=current_user['id'],
        email=current_user['email'],
        is_admin=current_user.get('is_admin', False)
    )


@router.get("/status")
async def auth_status(
    auth: Optional[AuthService] = Depends(get_auth)
):
    """
    Check if authentication service is available.
    """
    return {
        "available": auth is not None,
        "provider": "jwt"
    }
