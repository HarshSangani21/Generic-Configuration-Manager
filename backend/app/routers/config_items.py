"""
Config Item routes — CRUD with type validation, versioning, history, and rollback.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.project import Project
from app.models.environment import Environment
from app.models.config_item import ConfigItem
from app.models.config_history import ConfigHistory
from app.auth.dependencies import get_current_user, require_role
from app.cache import delete_cached_config
from app.sse import publish_config_change
from app.schemas.config_item import (
    ConfigItemCreate,
    ConfigItemUpdate,
    ConfigItemResponse,
    ConfigHistoryResponse,
)

router = APIRouter(
    prefix="/api/v1/projects/{project_slug}/environments/{env_slug}/configs",
    tags=["Config Items"],
)


async def _get_env_for_user(
    project_slug: str, env_slug: str, user: User, db: AsyncSession
) -> tuple[Project, Environment]:
    """Helper: resolve project + environment, ensuring org ownership."""
    result = await db.execute(
        select(Project).where(
            Project.slug == project_slug,
            Project.org_id == user.org_id,
        )
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    result = await db.execute(
        select(Environment).where(
            Environment.project_id == project.id,
            Environment.slug == env_slug,
        )
    )
    env = result.scalar_one_or_none()
    if not env:
        raise HTTPException(status_code=404, detail="Environment not found")

    return project, env


def _wrap_value(value: Any, value_type: str) -> Any:
    """Wrap a value for JSONB storage. JSONB needs JSON-compatible values."""
    return value


def _mask_secret(config: ConfigItem) -> ConfigItem:
    """Mask secret values for display — returns the same object with value masked."""
    if config.is_secret:
        config.value = "******"
    return config


# =============================================
# CRUD Endpoints
# =============================================

@router.get("/", response_model=list[ConfigItemResponse])
async def list_configs(
    project_slug: str,
    env_slug: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all config items for a project environment."""
    project, env = await _get_env_for_user(project_slug, env_slug, current_user, db)

    result = await db.execute(
        select(ConfigItem)
        .where(ConfigItem.environment_id == env.id)
        .order_by(ConfigItem.key)
    )
    configs = result.scalars().all()
    return [ConfigItemResponse.model_validate(_mask_secret(c)) for c in configs]


@router.post("/", response_model=ConfigItemResponse, status_code=status.HTTP_201_CREATED)
async def create_config(
    project_slug: str,
    env_slug: str,
    body: ConfigItemCreate,
    current_user: Annotated[User, Depends(require_role("admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new config item."""
    project, env = await _get_env_for_user(project_slug, env_slug, current_user, db)

    # Check key uniqueness within environment
    existing = await db.execute(
        select(ConfigItem).where(
            ConfigItem.environment_id == env.id,
            ConfigItem.key == body.key,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Config key '{body.key}' already exists in this environment",
        )

    config = ConfigItem(
        environment_id=env.id,
        key=body.key,
        value=_wrap_value(body.value, body.value_type),
        value_type=body.value_type,
        description=body.description,
        is_secret=body.is_secret,
        version=1,
    )
    db.add(config)
    await db.flush()

    # Record history
    history = ConfigHistory(
        config_item_id=config.id,
        changed_by=current_user.id,
        old_value=None,
        new_value=config.value,
        version=1,
        change_type="created",
    )
    db.add(history)
    await db.commit()
    await delete_cached_config(project_slug, env_slug)
    await publish_config_change(project_slug, env_slug, config.key, config.value, config.version)

    return ConfigItemResponse.model_validate(_mask_secret(config))


@router.get("/{key}", response_model=ConfigItemResponse)
async def get_config(
    project_slug: str,
    env_slug: str,
    key: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Get a specific config item by key."""
    project, env = await _get_env_for_user(project_slug, env_slug, current_user, db)

    result = await db.execute(
        select(ConfigItem).where(
            ConfigItem.environment_id == env.id,
            ConfigItem.key == key,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail=f"Config key '{key}' not found")

    return ConfigItemResponse.model_validate(_mask_secret(config))


@router.put("/{key}", response_model=ConfigItemResponse)
async def update_config(
    project_slug: str,
    env_slug: str,
    key: str,
    body: ConfigItemUpdate,
    current_user: Annotated[User, Depends(require_role("admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a config item's value. Increments version and records history."""
    project, env = await _get_env_for_user(project_slug, env_slug, current_user, db)

    result = await db.execute(
        select(ConfigItem).where(
            ConfigItem.environment_id == env.id,
            ConfigItem.key == key,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail=f"Config key '{key}' not found")

    old_value = config.value

    # Update fields
    if body.value is not None:
        # Validate value matches the existing value_type
        type_checks = {
            "string": lambda v: isinstance(v, str),
            "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
            "boolean": lambda v: isinstance(v, bool),
            "json": lambda v: isinstance(v, (dict, list)),
        }
        checker = type_checks.get(config.value_type)
        if checker and not checker(body.value):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Value does not match type '{config.value_type}'",
            )
        config.value = _wrap_value(body.value, config.value_type)

    if body.description is not None:
        config.description = body.description
    if body.is_secret is not None:
        config.is_secret = body.is_secret

    # Increment version
    config.version += 1

    # Record history
    history = ConfigHistory(
        config_item_id=config.id,
        changed_by=current_user.id,
        old_value=old_value,
        new_value=config.value,
        version=config.version,
        change_type="updated",
    )
    db.add(history)
    await db.commit()
    await delete_cached_config(project_slug, env_slug)
    await publish_config_change(project_slug, env_slug, config.key, config.value, config.version)

    return ConfigItemResponse.model_validate(_mask_secret(config))


@router.delete("/{key}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_config(
    project_slug: str,
    env_slug: str,
    key: str,
    current_user: Annotated[User, Depends(require_role("admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete a config item. Records deletion in history."""
    project, env = await _get_env_for_user(project_slug, env_slug, current_user, db)

    result = await db.execute(
        select(ConfigItem).where(
            ConfigItem.environment_id == env.id,
            ConfigItem.key == key,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail=f"Config key '{key}' not found")

    # Record deletion in history before deleting
    history = ConfigHistory(
        config_item_id=config.id,
        changed_by=current_user.id,
        old_value=config.value,
        new_value=None,
        version=config.version + 1,
        change_type="deleted",
    )
    db.add(history)
    await db.flush()

    await db.delete(config)
    await db.commit()
    await delete_cached_config(project_slug, env_slug)
    await publish_config_change(project_slug, env_slug, key, None, config.version + 1)


# =============================================
# History & Rollback
# =============================================

@router.get("/{key}/history", response_model=list[ConfigHistoryResponse])
async def get_config_history(
    project_slug: str,
    env_slug: str,
    key: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Get the version history of a config item."""
    project, env = await _get_env_for_user(project_slug, env_slug, current_user, db)

    result = await db.execute(
        select(ConfigItem).where(
            ConfigItem.environment_id == env.id,
            ConfigItem.key == key,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail=f"Config key '{key}' not found")

    result = await db.execute(
        select(ConfigHistory)
        .where(ConfigHistory.config_item_id == config.id)
        .order_by(ConfigHistory.version.desc())
    )
    history = result.scalars().all()
    return [ConfigHistoryResponse.model_validate(h) for h in history]


@router.post("/{key}/rollback/{version}", response_model=ConfigItemResponse)
async def rollback_config(
    project_slug: str,
    env_slug: str,
    key: str,
    version: int,
    current_user: Annotated[User, Depends(require_role("admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Rollback a config item to a specific version."""
    project, env = await _get_env_for_user(project_slug, env_slug, current_user, db)

    # Get the config
    result = await db.execute(
        select(ConfigItem).where(
            ConfigItem.environment_id == env.id,
            ConfigItem.key == key,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail=f"Config key '{key}' not found")

    # Find the target version in history
    result = await db.execute(
        select(ConfigHistory).where(
            ConfigHistory.config_item_id == config.id,
            ConfigHistory.version == version,
        )
    )
    target_history = result.scalar_one_or_none()
    if not target_history:
        raise HTTPException(
            status_code=404,
            detail=f"Version {version} not found for key '{key}'",
        )

    old_value = config.value
    rollback_value = target_history.new_value

    # Apply the rollback
    config.value = rollback_value
    config.version += 1

    # Record rollback in history
    history = ConfigHistory(
        config_item_id=config.id,
        changed_by=current_user.id,
        old_value=old_value,
        new_value=rollback_value,
        version=config.version,
        change_type=f"rollback_to_v{version}",
    )
    db.add(history)
    await db.commit()
    await delete_cached_config(project_slug, env_slug)
    await publish_config_change(project_slug, env_slug, config.key, config.value, config.version)

    return ConfigItemResponse.model_validate(_mask_secret(config))
