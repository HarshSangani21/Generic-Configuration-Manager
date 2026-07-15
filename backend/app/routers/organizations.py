"""
Organization routes — CRUD for the current user's organization.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.models.organization import Organization
from app.auth.dependencies import get_current_user, require_role
from app.schemas.organization import OrganizationResponse, OrganizationUpdate
from app.utils import slugify

router = APIRouter(prefix="/api/v1/orgs", tags=["Organizations"])


@router.get("/current", response_model=OrganizationResponse)
async def get_current_org(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Get the current user's organization."""
    result = await db.execute(
        select(Organization).where(Organization.id == current_user.org_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return OrganizationResponse.model_validate(org)


@router.put("/current", response_model=OrganizationResponse)
async def update_current_org(
    body: OrganizationUpdate,
    current_user: Annotated[User, Depends(require_role("owner"))],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update the current organization. Requires owner role."""
    result = await db.execute(
        select(Organization).where(Organization.id == current_user.org_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    org.name = body.name
    org.slug = slugify(body.name)

    # Check slug uniqueness
    existing = await db.execute(
        select(Organization).where(
            Organization.slug == org.slug,
            Organization.id != org.id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Slug '{org.slug}' already in use",
        )

    return OrganizationResponse.model_validate(org)
