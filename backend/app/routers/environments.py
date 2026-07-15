"""
Environment routes — CRUD for environments within a project.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.user import User
from app.models.project import Project
from app.models.environment import Environment
from app.auth.dependencies import get_current_user, require_role
from app.schemas.environment import EnvironmentCreate, EnvironmentUpdate, EnvironmentResponse
from app.utils import slugify

router = APIRouter(prefix="/api/v1/projects/{project_slug}/environments", tags=["Environments"])


async def _get_project_for_user(
    project_slug: str, user: User, db: AsyncSession
) -> Project:
    """Helper: fetch a project by slug, ensuring it belongs to the user's org."""
    result = await db.execute(
        select(Project).where(
            Project.slug == project_slug,
            Project.org_id == user.org_id,
        )
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.get("/", response_model=list[EnvironmentResponse])
async def list_environments(
    project_slug: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all environments for a project."""
    project = await _get_project_for_user(project_slug, current_user, db)

    result = await db.execute(
        select(Environment)
        .where(Environment.project_id == project.id)
        .order_by(Environment.sort_order)
    )
    envs = result.scalars().all()
    return [EnvironmentResponse.model_validate(e) for e in envs]


@router.post("/", response_model=EnvironmentResponse, status_code=status.HTTP_201_CREATED)
async def create_environment(
    project_slug: str,
    body: EnvironmentCreate,
    current_user: Annotated[User, Depends(require_role("admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new environment in a project."""
    project = await _get_project_for_user(project_slug, current_user, db)
    slug = slugify(body.name)

    # Check uniqueness within project
    existing = await db.execute(
        select(Environment).where(
            Environment.project_id == project.id,
            Environment.slug == slug,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Environment '{slug}' already exists in this project",
        )

    env = Environment(
        project_id=project.id,
        name=body.name,
        slug=slug,
        color=body.color,
        sort_order=body.sort_order,
    )
    db.add(env)
    await db.flush()

    return EnvironmentResponse.model_validate(env)


@router.get("/{env_slug}", response_model=EnvironmentResponse)
async def get_environment(
    project_slug: str,
    env_slug: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Get a specific environment by slug."""
    project = await _get_project_for_user(project_slug, current_user, db)

    result = await db.execute(
        select(Environment).where(
            Environment.project_id == project.id,
            Environment.slug == env_slug,
        )
    )
    env = result.scalar_one_or_none()
    if not env:
        raise HTTPException(status_code=404, detail="Environment not found")

    return EnvironmentResponse.model_validate(env)


@router.put("/{env_slug}", response_model=EnvironmentResponse)
async def update_environment(
    project_slug: str,
    env_slug: str,
    body: EnvironmentUpdate,
    current_user: Annotated[User, Depends(require_role("admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update an environment."""
    project = await _get_project_for_user(project_slug, current_user, db)

    result = await db.execute(
        select(Environment).where(
            Environment.project_id == project.id,
            Environment.slug == env_slug,
        )
    )
    env = result.scalar_one_or_none()
    if not env:
        raise HTTPException(status_code=404, detail="Environment not found")

    if body.name is not None:
        new_slug = slugify(body.name)
        existing = await db.execute(
            select(Environment).where(
                Environment.project_id == project.id,
                Environment.slug == new_slug,
                Environment.id != env.id,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Environment slug '{new_slug}' already exists",
            )
        env.name = body.name
        env.slug = new_slug

    if body.color is not None:
        env.color = body.color
    if body.sort_order is not None:
        env.sort_order = body.sort_order

    return EnvironmentResponse.model_validate(env)


@router.delete("/{env_slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_environment(
    project_slug: str,
    env_slug: str,
    current_user: Annotated[User, Depends(require_role("owner"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete an environment and all its config items."""
    project = await _get_project_for_user(project_slug, current_user, db)

    result = await db.execute(
        select(Environment).where(
            Environment.project_id == project.id,
            Environment.slug == env_slug,
        )
    )
    env = result.scalar_one_or_none()
    if not env:
        raise HTTPException(status_code=404, detail="Environment not found")

    await db.delete(env)
