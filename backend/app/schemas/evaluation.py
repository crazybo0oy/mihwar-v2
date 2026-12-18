from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("*", mode="before")
    @classmethod
    def _blank(cls, v):
        return None if isinstance(v, str) and not v.strip() else v


# ------------------------------------------------------------------ criteria
class CriterionIn(_In):
    criterion_id: UUID | None = None
    name_ar: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    weight: int = Field(ge=1, le=100)


class CriteriaSetIn(_In):
    expected_set_no: int | None
    note: str = Field(min_length=3, max_length=1000, description="سبب التعديل (يحفظ مع الإصدار)")
    criteria: list[CriterionIn] = Field(min_length=1, max_length=40)


# ------------------------------------------------------------------ evaluations
class EvaluationCreate(_In):
    from_previous: bool = True


class ScoreIn(_In):
    id: UUID
    state: Literal["scored", "not_evaluated", "not_applicable"]
    score: int | None = Field(default=None, ge=1, le=5)
    justification: str | None = Field(default=None, max_length=5000)
    evidence: str | None = Field(default=None, max_length=5000)

    @model_validator(mode="after")
    def _check(self):
        if self.state == "scored" and self.score is None:
            raise ValueError("اختر درجة من 1 إلى 5 أو حدد \"لم يتم التقييم\" أو \"لا ينطبق\".")
        if self.state != "scored":
            self.score = None
        return self


class EvaluationUpdate(_In):
    version: int = Field(ge=1)
    summary: str | None = Field(default=None, max_length=5000)
    scores: list[ScoreIn] = Field(default_factory=list, max_length=40)


class EvaluationApprove(_In):
    version: int = Field(ge=1)
    next_review_date: date | None = None
    summary: str | None = Field(default=None, max_length=5000)


class VersionIn(_In):
    version: int = Field(ge=1)


# ------------------------------------------------------------------ gaps / opportunities / recommendation
class GapIn(_In):
    gap_type_id: UUID
    criterion_id: UUID | None = None
    description: str = Field(min_length=3, max_length=5000)
    cause: str | None = Field(default=None, max_length=5000)
    impact: str | None = Field(default=None, max_length=5000)
    severity: Literal["critical", "high", "medium", "low"]


class GapUpdate(GapIn):
    version: int = Field(ge=1)


class OpportunityIn(_In):
    gap_id: UUID | None = None
    opportunity: str = Field(min_length=3, max_length=5000)
    proposed_action: str | None = Field(default=None, max_length=5000)
    priority_id: UUID
    responsible: str | None = Field(default=None, max_length=200)
    target_date: date | None = None
    estimated_cost: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    resources: str | None = Field(default=None, max_length=5000)
    # 2.0.0-b4: statuses change through the change-request actions only; kept for older clients (must be
    # absent or equal to the current status)
    status: Literal["proposed", "under_study", "approved", "in_progress", "completed", "deferred", "rejected",
                    "cancelled"] | None = None
    outcome: str | None = Field(default=None, max_length=5000)
    evidence: str | None = Field(default=None, max_length=5000)
    attachment_id: UUID | None = None
    completed_on: date | None = None


class OpportunityUpdate(OpportunityIn):
    version: int = Field(ge=1)


class RecommendationIn(_In):
    recommendation: Literal["continue", "update_content", "improve_design", "improve_technical", "redevelop",
                            "merge", "retire", "further_study"]
    priority_id: UUID
    merge_with_id: UUID | None = None
    justification: str = Field(min_length=3, max_length=5000)
    current_version: int | None = None
