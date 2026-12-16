"""Organizational structure and generic reference lists."""
import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import AuditMixin, Base, UUIDPrimaryKey

DEPARTMENT_LEVELS = ("sector", "department", "section")


class Department(UUIDPrimaryKey, AuditMixin, Base):
    """Hierarchy: sector (القطاع) > department (الإدارة) > section (القسم)."""

    __tablename__ = "departments"
    __table_args__ = (
        CheckConstraint("level_code IN ('sector','department','section')", name="level"),
    )

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name_ar: Mapped[str] = mapped_column(String(150), nullable=False)
    name_en: Mapped[str | None] = mapped_column(String(150))
    level_code: Mapped[str] = mapped_column(String(20), nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("departments.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class ReferenceData(UUIDPrimaryKey, AuditMixin, Base):
    """Configurable option lists (categories, technologies, engines, statuses, ...).

    Options are deactivated (is_active = false), never deleted, so historical
    records that reference them keep their meaning.
    """

    __tablename__ = "reference_data"
    __table_args__ = (UniqueConstraint("category", "code"),)

    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(60), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    name_en: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("reference_data.id"))
    sort_order: Mapped[int] = mapped_column(default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
