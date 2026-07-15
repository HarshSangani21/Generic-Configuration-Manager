"""
Project routes — CRUD for projects within the user's organization.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.project import Project
from app.auth.dependencies import get_current_user, require_role
from app.schemas.project import ProjectCreate, ProjectUpdate, ProjectResponse
from app.utils import slugify

router = APIRouter(prefix="/api/v1/projects", tags=["Projects"])


@router.get("/", response_model=list[ProjectResponse])
async def list_projects(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List all projects in the current user's organization."""
    result = await db.execute(
        select(Project)
        .where(Project.org_id == current_user.org_id)
        .order_by(Project.created_at.desc())
    )
    projects = result.scalars().all()
    return [ProjectResponse.model_validate(p) for p in projects]


@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: ProjectCreate,
    current_user: Annotated[User, Depends(require_role("admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a new project. Requires admin role or higher."""
    slug = slugify(body.name)

    # Check slug uniqueness
    existing = await db.execute(select(Project).where(Project.slug == slug))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Project slug '{slug}' already exists",
        )

    project = Project(
        org_id=current_user.org_id,
        name=body.name,
        slug=slug,
        description=body.description,
    )
    db.add(project)
    await db.flush()

    return ProjectResponse.model_validate(project)


@router.get("/{project_slug}", response_model=ProjectResponse)
async def get_project(
    project_slug: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Get a project by slug."""
    result = await db.execute(
        select(Project).where(
            Project.slug == project_slug,
            Project.org_id == current_user.org_id,
        )
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return ProjectResponse.model_validate(project)


@router.put("/{project_slug}", response_model=ProjectResponse)
async def update_project(
    project_slug: str,
    body: ProjectUpdate,
    current_user: Annotated[User, Depends(require_role("admin"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a project. Requires admin role or higher."""
    result = await db.execute(
        select(Project).where(
            Project.slug == project_slug,
            Project.org_id == current_user.org_id,
        )
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if body.name is not None:
        new_slug = slugify(body.name)
        # Check slug uniqueness
        existing = await db.execute(
            select(Project).where(Project.slug == new_slug, Project.id != project.id)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Project slug '{new_slug}' already exists",
            )
        project.name = body.name
        project.slug = new_slug

    if body.description is not None:
        project.description = body.description

    return ProjectResponse.model_validate(project)


@router.delete("/{project_slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_slug: str,
    current_user: Annotated[User, Depends(require_role("owner"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete a project and all its data. Requires owner role."""
    result = await db.execute(
        select(Project).where(
            Project.slug == project_slug,
            Project.org_id == current_user.org_id,
        )
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    await db.delete(project)
