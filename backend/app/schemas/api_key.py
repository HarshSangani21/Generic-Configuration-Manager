"""
Pydantic schemas for API Key management.
"""

import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class ApiKeyCreate(BaseModel):
    label: str = Field(..., min_length=1, max_length=255, description="A description of what this key is for")
    environment_id: Optional[uuid.UUID] = Field(None, description="Scope this key to a specific environment (optional)")
    permission: str = Field("read", description="Permission level: 'read' or 'read_write'")
    expires_in_days: Optional[int] = Field(None, ge=1, description="Number of days until the key expires")


class ApiKeyResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    environment_id: Optional[uuid.UUID]
    key_prefix: str
    label: str
    permission: str
    is_active: bool
    expires_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class ApiKeyCreateResponse(BaseModel):
    api_key: str = Field(..., description="The plain text API key. ONLY SHOWN ONCE upon creation.")
    details: ApiKeyResponse
