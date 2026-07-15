"""
FastAPI dependencies for authentication.
Extracts and validates the current user from JWT tokens.
"""

import uuid
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.auth.utils import decode_token

# Bearer token security scheme
security = HTTPBearer()


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """
    Dependency that extracts and validates the current user from a JWT.
    Returns the full User ORM object.
    """
    token = credentials.credentials

    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return user


def require_role(minimum_role: str):
    """
    Dependency factory that enforces a minimum role level.
    Role hierarchy: owner > admin > viewer
    """
    role_levels = {"viewer": 0, "admin": 1, "owner": 2}

    async def check_role(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        user_level = role_levels.get(current_user.role, 0)
        required_level = role_levels.get(minimum_role, 0)

        if user_level < required_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires '{minimum_role}' role or higher",
            )
        return current_user

    return check_role


from fastapi.security import APIKeyHeader, APIKeyQuery
from app.models.api_key import ApiKey
from app.auth.utils import hash_api_key
from datetime import datetime, timezone

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
api_key_query = APIKeyQuery(name="api_key", auto_error=False)


async def get_valid_api_key(
    x_api_key_header: Annotated[str | None, Depends(api_key_header)],
    x_api_key_query: Annotated[str | None, Depends(api_key_query)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ApiKey:
    """
    Dependency that extracts and validates the API key from the X-API-Key header
    or the api_key query parameter. Returns the validated ApiKey ORM object.
    """
    x_api_key = x_api_key_header or x_api_key_query
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API Key in X-API-Key header or api_key query parameter",
        )

    # Hash the key to lookup
    hashed = hash_api_key(x_api_key)

    # Query key and fetch related project/environment
    result = await db.execute(
        select(ApiKey).where(ApiKey.key_hash == hashed)
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API Key",
        )

    if not api_key.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API Key is inactive",
        )

    if api_key.expires_at:
        # Convert expires_at to timezone-aware if it is native, or compare directly
        expires_at = api_key.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at < datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="API Key has expired",
            )

    return api_key

