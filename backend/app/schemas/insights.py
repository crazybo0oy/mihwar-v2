from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class KpiDefinitionIn(_In):
    """Descriptive fields of a KPI card. The computed result, numerator and denominator are not editable."""
    name_ar: str = Field(min_length=3, max_length=250)
    description: str | None = Field(None, max_length=5000)
    kpi_type: Literal["process", "output", "quality", "outcome"]
    data_source: str | None = Field(None, max_length=300)
    frequency: Literal["monthly", "quarterly", "semiannual", "annual"]
    baseline: Decimal | None = Field(None, ge=0, le=1000000, max_digits=12, decimal_places=2)
    target: Decimal | None = Field(None, ge=0, le=1000000, max_digits=12, decimal_places=2)
    owner: str | None = Field(None, max_length=200)
    notes: str | None = Field(None, max_length=5000)
    version: int = Field(ge=1)


class KpiRecordIn(_In):
    period_start: date
    period_end: date
    kpi_id: UUID | None = None
    notes: str | None = Field(None, max_length=2000)


class UiConfigIn(BaseModel):
    config: dict
    version: int = Field(ge=0)


class IdentityIn(_In):
    system_name_ar: str | None = Field(None, max_length=100)
    system_name_en: str | None = Field(None, max_length=100)
    system_subtitle: str | None = Field(None, max_length=200)
    organization_name: str | None = Field(None, max_length=200)
    login_notice: str | None = Field(None, max_length=1000)


class DemoIn(BaseModel):
    enabled: bool
    cards: dict = Field(default_factory=dict)
    charts: dict = Field(default_factory=dict)
    version: int = Field(ge=0)


class ImportRowIn(BaseModel):
    values: dict[str, str | None] | None = None
    skip: bool | None = None
    version: int = Field(ge=1)


class VersionIn(BaseModel):
    version: int = Field(ge=1)
