"""
Pydantic schemas for Environment endpoints.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class EnvironmentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    color: str = Field("#6C63FF", pattern=r"^#[0-9A-Fa-f]{6}$")
    sort_order: int = 0


class EnvironmentUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    color: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")
    sort_order: int | None = None


class EnvironmentResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    slug: str
    color: str
    sort_order: int
    created_at: datetime

    model_config = {"from_attributes": True}
