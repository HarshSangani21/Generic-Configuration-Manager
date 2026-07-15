from typing import Annotated, Any
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.api_key import ApiKey
from app.models.project import Project
from app.models.environment import Environment
from app.models.config_item import ConfigItem
from app.auth import get_valid_api_key
from app.cache import get_cached_config, set_cached_config
from app.schemas.config_delivery import ConfigDeliveryResponse, ConfigDeliverySingleResponse
from app.sse import config_event_generator

router = APIRouter(prefix="/api/v1/config", tags=["Config Delivery"])


@router.get("/{project_slug}/{env_slug}", response_model=ConfigDeliveryResponse)
async def get_config(
    project_slug: str,
    env_slug: str,
    api_key: Annotated[ApiKey, Depends(get_valid_api_key)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Fetch all configuration items for a specific project and environment.
    Uses Redis cache-aside caching. Authenticated via X-API-Key header.
    """
    # 1. Authorize project
    proj_result = await db.execute(
        select(Project).where(Project.slug == project_slug)
    )
    project = proj_result.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    # API key must match the project
    if api_key.project_id != project.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="API Key is not authorized for this project",
        )

    # 2. Authorize environment
    env_result = await db.execute(
        select(Environment).where(
            Environment.project_id == project.id,
            Environment.slug == env_slug,
        )
    )
    environment = env_result.scalar_one_or_none()
    if not environment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Environment not found",
        )

    # If the API key is scoped to a specific environment, it must match
    if api_key.environment_id and api_key.environment_id != environment.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="API Key is not authorized for this environment",
        )

    # 3. Cache Check
    cached_data = await get_cached_config(project_slug, env_slug)
    if cached_data is not None:
        return cached_data

    # 4. DB fetch (Cache Miss)
    config_result = await db.execute(
        select(ConfigItem).where(ConfigItem.environment_id == environment.id)
    )
    config_items = config_result.scalars().all()

    # Compute maximum version and flat config dictionary
    max_version = 0
    configs = {}
    for item in config_items:
        configs[item.key] = item.value
        if item.version > max_version:
            max_version = item.version

    response_data = {
        "project": project.slug,
        "environment": environment.slug,
        "version": max_version,
        "configs": configs,
    }

    # 5. Populate cache
    await set_cached_config(project_slug, env_slug, response_data)

    return response_data


@router.get("/{project_slug}/{env_slug}/stream")
async def stream_config(
    project_slug: str,
    env_slug: str,
    api_key: Annotated[ApiKey, Depends(get_valid_api_key)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Subscribe to real-time configuration updates via Server-Sent Events (SSE).
    Authenticated via query parameter '?api_key=...' or header 'X-API-Key'.
    """
    # 1. Authorize project
    proj_result = await db.execute(
        select(Project).where(Project.slug == project_slug)
    )
    project = proj_result.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    if api_key.project_id != project.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="API Key is not authorized for this project",
        )

    # 2. Authorize environment
    env_result = await db.execute(
        select(Environment).where(
            Environment.project_id == project.id,
            Environment.slug == env_slug,
        )
    )
    environment = env_result.scalar_one_or_none()
    if not environment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Environment not found",
        )

    if api_key.environment_id and api_key.environment_id != environment.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="API Key is not authorized for this environment",
        )

    return StreamingResponse(
        config_event_generator(project.slug, environment.slug),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disables proxy buffering (important for GCP Cloud Run/Nginx)
        },
    )


@router.get("/{project_slug}/{env_slug}/{key}", response_model=ConfigDeliverySingleResponse)
async def get_config_key(
    project_slug: str,
    env_slug: str,
    key: str,
    api_key: Annotated[ApiKey, Depends(get_valid_api_key)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Fetch a single configuration item value by key. Authenticated via X-API-Key header.
    """
    # 1. Authorize project
    proj_result = await db.execute(
        select(Project).where(Project.slug == project_slug)
    )
    project = proj_result.scalar_one_or_none()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    if api_key.project_id != project.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="API Key is not authorized for this project",
        )

    # 2. Authorize environment
    env_result = await db.execute(
        select(Environment).where(
            Environment.project_id == project.id,
            Environment.slug == env_slug,
        )
    )
    environment = env_result.scalar_one_or_none()
    if not environment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Environment not found",
        )

    if api_key.environment_id and api_key.environment_id != environment.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="API Key is not authorized for this environment",
        )

    # 3. DB fetch
    config_result = await db.execute(
        select(ConfigItem).where(
            ConfigItem.environment_id == environment.id,
            ConfigItem.key == key,
        )
    )
    item = config_result.scalar_one_or_none()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Configuration key '{key}' not found",
        )

    return {
        "key": item.key,
        "value": item.value,
        "value_type": item.value_type,
        "version": item.version,
    }

