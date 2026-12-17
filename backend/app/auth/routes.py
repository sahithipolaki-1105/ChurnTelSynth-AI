"""
ChurnTelSynth AI - Authentication API Routes
Provides registration, login, logout, and current-user session endpoints.
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Response, status

from ..storage.db_config import DuplicateRecordError
from .models import UserRepository, get_user_repository
from .schemas import AuthResponse, MessageResponse, UserLoginRequest, UserRegisterRequest, UserResponse
from .security import (
    clear_auth_cookie,
    create_access_token,
    get_current_user,
    hash_password,
    set_auth_cookie,
    verify_dummy_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _to_user_response(user: Dict[str, Any]) -> UserResponse:
    """Explicitly constructs a sanitized UserResponse without password_hash."""
    return UserResponse(
        id=user["id"],
        full_name=user["full_name"],
        email=user["email"],
        created_at=user["created_at"],
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    req: UserRegisterRequest,
    user_repo: UserRepository = Depends(get_user_repository),
):
    """Registers a new user with validated email, strong password rules, and Argon2 hashing."""
    existing = user_repo.get_user_by_email(req.email)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    password_hash = hash_password(req.password)
    try:
        created_user = user_repo.create_user(
            full_name=req.full_name,
            email=req.email,
            password_hash=password_hash,
        )
    except DuplicateRecordError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    return AuthResponse(
        success=True,
        message="Account registered successfully.",
        user=_to_user_response(created_user),
    )


@router.post("/login", response_model=AuthResponse)
def login_user(
    req: UserLoginRequest,
    response: Response,
    user_repo: UserRepository = Depends(get_user_repository),
):
    """Authenticates a user and issues a signed JWT stored in an HttpOnly cookie."""
    user = user_repo.get_user_by_email(req.email, include_hash=True)
    if user is None:
        verify_dummy_password(req.password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not verify_password(req.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    try:
        token = create_access_token(user_id=user["id"], email=user["email"])
    except RuntimeError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service is misconfigured.",
        )

    set_auth_cookie(response, token)
    return AuthResponse(
        success=True,
        message="Login successful.",
        user=_to_user_response(user),
    )


@router.post("/logout", response_model=MessageResponse)
def logout_user(response: Response):
    """Clears the HttpOnly JWT session cookie."""
    clear_auth_cookie(response)
    return MessageResponse(
        success=True,
        message="Logged out successfully.",
    )


@router.get("/me", response_model=AuthResponse)
def get_me(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Returns the currently authenticated user profile from the active JWT session."""
    return AuthResponse(
        success=True,
        message="Authenticated session active.",
        user=_to_user_response(current_user),
    )
