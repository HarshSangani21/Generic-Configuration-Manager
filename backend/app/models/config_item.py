"""
ConfigItem model — the actual key-value configuration entries.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Text, Integer, Boolean, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class ConfigItem(Base):
    __tablename__ = "config_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    environment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("environments.id", ondelete="CASCADE"), nullable=False
    )
    key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    value: Mapped[dict | str | int | bool | None] = mapped_column(JSONB, nullable=True)
    value_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="string"
    )  # string | integer | boolean | json
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_secret: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    environment = relationship("Environment", back_populates="config_items")
    history = relationship("ConfigHistory", back_populates="config_item", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<ConfigItem(key={self.key!r}, value_type={self.value_type!r}, v{self.version})>"
