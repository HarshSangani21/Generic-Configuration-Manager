"""
Pydantic schemas for ConfigItem endpoints.
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator


VALID_VALUE_TYPES = {"string", "integer", "boolean", "json"}


class ConfigItemCreate(BaseModel):
    key: str = Field(..., min_length=1, max_length=255, pattern=r"^[a-zA-Z_][a-zA-Z0-9_.]*$")
    value: Any = None
    value_type: str = Field("string", description="One of: string, integer, boolean, json")
    description: str | None = None
    is_secret: bool = False

    @model_validator(mode="after")
    def validate_value_type(self):
        if self.value_type not in VALID_VALUE_TYPES:
            raise ValueError(f"value_type must be one of: {VALID_VALUE_TYPES}")
        return self

    @model_validator(mode="after")
    def validate_value_matches_type(self):
        if self.value is None:
            return self

        type_checks = {
            "string": lambda v: isinstance(v, str),
            "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
            "boolean": lambda v: isinstance(v, bool),
            "json": lambda v: isinstance(v, (dict, list)),
        }
        checker = type_checks.get(self.value_type)
        if checker and not checker(self.value):
            raise ValueError(
                f"Value {self.value!r} does not match declared type '{self.value_type}'"
            )
        return self


class ConfigItemUpdate(BaseModel):
    value: Any = None
    description: str | None = None
    is_secret: bool | None = None

    @model_validator(mode="after")
    def require_at_least_one_field(self):
        if self.value is None and self.description is None and self.is_secret is None:
            raise ValueError("At least one field must be provided for update")
        return self


class ConfigItemResponse(BaseModel):
    id: uuid.UUID
    environment_id: uuid.UUID
    key: str
    value: Any
    value_type: str
    description: str | None
    is_secret: bool
    version: int
    updated_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class ConfigHistoryResponse(BaseModel):
    id: uuid.UUID
    config_item_id: uuid.UUID
    changed_by: uuid.UUID | None
    old_value: Any
    new_value: Any
    version: int
    change_type: str
    changed_at: datetime

    model_config = {"from_attributes": True}
