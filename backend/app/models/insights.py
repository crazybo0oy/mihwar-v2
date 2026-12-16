"""KPIs, dashboard and UI customisation, isolated demo-display values, import batches (phase 5).

JSON payloads are stored as Text (not JSONB) for Oracle portability.
`demo_dashboard_settings` holds the manually editable presentation values of the demo display mode;
it is never read by the KPI, report or real dashboard calculations.
"""
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import AuditMixin, Base, UUIDPrimaryKey, utcnow


class KpiDefinition(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "kpi_definitions"
    __table_args__ = (
        CheckConstraint("kpi_type IN ('process','output','quality','outcome')", name="kpi_type"),
        CheckConstraint("unit IN ('percent','days','count')", name="unit"),
        CheckConstraint("frequency IN ('monthly','quarterly','semiannual','annual')", name="frequency"),
        CheckConstraint("direction IN ('higher','lower')", name="direction"),
    )

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name_ar: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    kpi_type: Mapped[str] = mapped_column(String(10), nullable=False)
    formula: Mapped[str] = mapped_column(Text, nullable=False)
    unit: Mapped[str] = mapped_column(String(10), nullable=False, default="percent")
    data_source: Mapped[str | None] = mapped_column(String(300))
    frequency: Mapped[str] = mapped_column(String(12), nullable=False, default="quarterly")
    direction: Mapped[str] = mapped_column(String(6), nullable=False, default="higher")
    baseline: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    target: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    owner: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class KpiRecord(UUIDPrimaryKey, Base):
    """A recorded measurement of a KPI for a period (computed from the database, never typed in)."""
    __tablename__ = "kpi_records"
    __table_args__ = (
        UniqueConstraint("kpi_id", "period_start", "period_end"),
        Index("ix_kpi_records_kpi", "kpi_id", "period_end"),
    )

    kpi_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("kpi_definitions.id"), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    numerator: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    denominator: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    value: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    target: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    achievement_pct: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    notes: Mapped[str | None] = mapped_column(Text)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))


class DashboardSetting(Base):
    """UI customisation: identity texts, colours, font, logo, menu labels, dashboard cards and charts."""
    __tablename__ = "dashboard_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow,
                                                 nullable=False)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __mapper_args__ = {"version_id_col": version}


class DemoDashboardSetting(Base):
    """Presentation-only values for the demo display mode. Isolated from all real calculations."""
    __tablename__ = "demo_dashboard_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow,
                                                 nullable=False)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __mapper_args__ = {"version_id_col": version}


class ImportBatch(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "import_batches"
    __table_args__ = (CheckConstraint("status IN ('preview','committed','cancelled')", name="status"),)

    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="preview")
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    imported_rows: Mapped[int | None] = mapped_column(Integer)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    result_summary: Mapped[str | None] = mapped_column(Text)
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
