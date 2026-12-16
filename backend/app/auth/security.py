"""
ChurnTelSynth AI - Authentication Security Utilities
Handles Argon2 password hashing, JWT creation/verification, HttpOnly cookie configuration,
and the reusable FastAPI current-user authentication dependency.
"""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Literal, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, Request, Response, status

from .models import UserRepository, get_user_repository

# Load backend/.env if present without exposing values
_ENV_PATH = Path(__file__).resolve().parent.parent.parent / ".env"
if _ENV_PATH.exists():
    load_dotenv(dotenv_path=_ENV_PATH)
else:
    load_dotenv()

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_COOKIE_NAME = os.getenv("JWT_COOKIE_NAME", "churntelsynth_access_token")

_password_hasher = PasswordHasher()
# Used when an email is not found so login latency stays uniform against timing enumeration
_DUMMY_PASSWORD_HASH = _password_hasher.hash("ChurnTelSynth!DummyTimingGuard99")


def get_jwt_secret_key() -> str:
    """
    Retrieves JWT_SECRET_KEY from environment variables.
    Never falls back to a hardcoded secret key.
    """
    secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if not secret:
        raise RuntimeError(
            "JWT_SECRET_KEY environment variable is not set. "
            "Configure a strong random secret in backend/.env."
        )
    return secret


def get_access_token_expire_minutes() -> int:
    """Returns configured JWT access token lifetime in minutes (default 60)."""
    raw = os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60").strip()
    try:
        minutes = int(raw)
        if minutes <= 0:
            raise ValueError
        return minutes
    except ValueError:
        return 60


def get_cookie_settings() -> Dict[str, Any]:
    """
    Returns HttpOnly, Secure, and SameSite cookie settings suitable for
    both local HTTP development and HTTPS production deployments.
    """
    env = os.getenv("APP_ENV", os.getenv("ENVIRONMENT", "development")).strip().lower()
    is_prod = env in ("prod", "production")

    secure_override = os.getenv("COOKIE_SECURE", "").strip().lower()
    if secure_override in ("1", "true", "yes"):
        cookie_secure = True
    elif secure_override in ("0", "false", "no"):
        cookie_secure = False
    else:
        cookie_secure = is_prod

    samesite_raw = os.getenv("COOKIE_SAMESITE", "lax").strip().lower()
    samesite: Literal["lax", "strict", "none"]
    if samesite_raw in ("lax", "strict", "none"):
        samesite = samesite_raw  # type: ignore[assignment]
    else:
        samesite = "lax"

    # Browsers reject SameSite=None cookies unless Secure=True
    if samesite == "none":
        cookie_secure = True

    return {
        "httponly": True,
        "secure": cookie_secure,
        "samesite": samesite,
        "path": "/",
    }


def hash_password(plain_password: str) -> str:
    """Hashes a plaintext password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verifies a plaintext password against a stored Argon2 hash."""
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_dummy_password(plain_password: str) -> None:
    """Executes constant-work Argon2 verification when an email does not exist."""
    verify_password(plain_password, _DUMMY_PASSWORD_HASH)


def needs_password_rehash(password_hash: str) -> bool:
    """Checks whether an Argon2 hash should be upgraded to current parameters."""
    try:
        return _password_hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return False


def create_access_token(
    user_id: int,
    email: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Creates a signed JWT access token with subject, email, issued-at, and expiration claims."""
    secret_key = get_jwt_secret_key()
    now = datetime.now(timezone.utc)
    lifetime = expires_delta if expires_delta is not None else timedelta(minutes=get_access_token_expire_minutes())
    expire_at = now + lifetime

    payload = {
        "sub": str(user_id),
        "email": email,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expire_at.timestamp()),
    }
    return jwt.encode(payload, secret_key, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Validates JWT signature, expiration, and claims. Raises HTTP 401 on failure."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication session.",
    )
    try:
        secret_key = get_jwt_secret_key()
    except RuntimeError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service is misconfigured.",
        )

    try:
        payload = jwt.decode(
            token,
            secret_key,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "sub", "iat"]},
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication session has expired.",
        )
    except jwt.InvalidTokenError:
        raise credentials_exception

    if payload.get("type") != "access" or not payload.get("sub"):
        raise credentials_exception

    return payload


def set_auth_cookie(response: Response, token: str) -> None:
    """Attaches the signed JWT in a secure HttpOnly cookie."""
    settings = get_cookie_settings()
    max_age = get_access_token_expire_minutes() * 60
    response.set_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        value=token,
        max_age=max_age,
        httponly=settings["httponly"],
        secure=settings["secure"],
        samesite=settings["samesite"],
        path=settings["path"],
    )


def clear_auth_cookie(response: Response) -> None:
    """Clears the JWT authentication cookie on logout."""
    settings = get_cookie_settings()
    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        httponly=settings["httponly"],
        secure=settings["secure"],
        samesite=settings["samesite"],
        path=settings["path"],
    )


def get_current_user(
    request: Request,
    user_repo: UserRepository = Depends(get_user_repository),
) -> Dict[str, Any]:
    """
    Reusable FastAPI dependency that validates the HttpOnly JWT cookie
    and returns the authenticated user's public profile.
    """
    token = request.cookies.get(ACCESS_TOKEN_COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated.",
        )

    payload = decode_access_token(token)
    try:
        user_id = int(payload["sub"])
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication session.",
        )

    user = user_repo.get_user_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user no longer exists.",
        )

    return user
