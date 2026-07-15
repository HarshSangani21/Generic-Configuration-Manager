"""
Pydantic schemas for the Config Delivery API.
"""

from typing import Dict, Any
from pydantic import BaseModel, Field


class ConfigDeliveryResponse(BaseModel):
    project: str = Field(..., description="The project slug")
    environment: str = Field(..., description="The environment slug")
    version: int = Field(..., description="The overall configuration version (maximum version of items in this environment)")
    configs: Dict[str, Any] = Field(..., description="Flat key-value dictionary of all configuration items")


class ConfigDeliverySingleResponse(BaseModel):
    key: str = Field(..., description="The configuration key")
    value: Any = Field(..., description="The configuration value")
    value_type: str = Field(..., description="The type of the configuration value")
    version: int = Field(..., description="The version of this specific config item")
