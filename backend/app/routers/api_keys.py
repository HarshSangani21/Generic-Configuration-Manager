"""
API Key routes — CRUD for managing API keys scoped to projects and environments.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.project import Project
from app.models.environment import Environment
from app.models.api_key import ApiKey
from app.auth import get_current_user, require_role, generate_api_key, hash_api_key
from app.schemas.api_key import ApiKeyCreate, ApiKeyResponse, ApiKeyCreateResponse

router = APIRouter(prefix="/api/v1/projects/{project_slug}/api-keys", tags=["API Keys"])


@router.get("/", response_model=list[ApiKeyResponse])
async def list_api_keys(
    project_slug: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all API keys for a specific project within the user's organization."""
    # Find the project
    proj_result = await db.execute(
        select(Project).where(
            Project.slug == project_slug,
            Project.org_id == current_user.org_id,
        )
    )
    project = proj_result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Fetch API keys
    keys_result = await db.execute(
        select(ApiKey)
        .where(ApiKey.project_id == project.id)
        .order_by(ApiKey.created_at.desc())
    )
    keys = keys_result.scalars().all()
    return [ApiKeyResponse.model_validate(k) for k in keys]


@router.post("/", response_model=ApiKeyCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    project_slug: str,
    body: ApiKeyCreate,
    current_user: Annotated[User, Depends(require_role("admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new API key for the project. Optional environment scope."""
    # Find the project
    proj_result = await db.execute(
        select(Project).where(
            Project.slug == project_slug,
            Project.org_id == current_user.org_id,
        )
    )
    project = proj_result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # If environment is specified, verify it belongs to the project
    env_id = None
    if body.environment_id:
        env_result = await db.execute(
            select(Environment).where(
                Environment.id == body.environment_id,
                Environment.project_id == project.id,
            )
        )
        environment = env_result.scalar_one_or_none()
        if not environment:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Environment does not exist or does not belong to this project",
            )
        env_id = environment.id

    if body.permission not in ("read", "read_write"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Permission must be either 'read' or 'read_write'",
        )

    # Generate API key
    raw_key = generate_api_key()
    key_hash = hash_api_key(raw_key)
    # Prefix includes "gcm_" (4 chars) + first 8 characters of token -> 12 chars
    key_prefix = raw_key[:12]

    # Calculate expiration
    expires_at = None
    if body.expires_in_days:
        expires_at = datetime.now(timezone.utc) + timedelta(days=body.expires_in_days)

    db_key = ApiKey(
        project_id=project.id,
        environment_id=env_id,
        key_hash=key_hash,
        key_prefix=key_prefix,
        label=body.label,
        permission=body.permission,
        is_active=True,
        expires_at=expires_at,
    )
    db.add(db_key)
    await db.flush()

    return ApiKeyCreateResponse(
        api_key=raw_key,
        details=ApiKeyResponse.model_validate(db_key),
    )


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_api_key(
    project_slug: str,
    key_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_role("admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete (revoke) an API key."""
    # Find the project
    proj_result = await db.execute(
        select(Project).where(
            Project.slug == project_slug,
            Project.org_id == current_user.org_id,
        )
    )
    project = proj_result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Find the API key
    key_result = await db.execute(
        select(ApiKey).where(
            ApiKey.id == key_id,
            ApiKey.project_id == project.id,
        )
    )
    api_key = key_result.scalar_one_or_none()
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    await db.delete(api_key)
    return
