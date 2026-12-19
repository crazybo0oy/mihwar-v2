from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

Section = Literal["basic", "administrative", "training", "design", "technical", "usage", "results", "attachments",
                  "review"]


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _blank(v):
    return None if isinstance(v, str) and not v.strip() else v


class AssignmentBase(_In):
    sections: list[Section] = Field(min_length=1, max_length=9)
    description: str | None = Field(default=None, max_length=5000)
    due_date: date | None = None
    priority: Literal["urgent", "high", "medium", "low"] = "medium"

    @field_validator("sections")
    @classmethod
    def _unique(cls, v):
        return list(dict.fromkeys(v))

    @field_validator("description", mode="before")
    @classmethod
    def _b(cls, v):
        return _blank(v)


class AssignmentCreate(AssignmentBase):
    scenario_id: UUID
    assignee_id: UUID


class AssignmentUpdate(AssignmentBase):
    status: Literal["new", "in_progress", "submitted", "returned", "completed", "cancelled"]
    reviewer_notes: str | None = Field(default=None, max_length=5000)
    version: int = Field(ge=1)

    @field_validator("reviewer_notes", mode="before")
    @classmethod
    def _b2(cls, v):
        return _blank(v)


class AssignmentOwnUpdate(_In):
    employee_notes: str | None = Field(default=None, max_length=5000)
    start: bool = False
    version: int = Field(ge=1)


class TransitionIn(_In):
    action: Literal["submit", "withdraw", "return", "forward", "approve", "reopen"]
    comment: str | None = Field(default=None, max_length=5000)
    version: int = Field(ge=1)


class CommentIn(_In):
    section_code: Section | None = None
    field_name: str | None = Field(default=None, max_length=60)
    comment: str = Field(min_length=2, max_length=5000)


class ResolveIn(_In):
    resolved: bool = True


class FlagIn(_In):
    section_code: Literal["basic", "administrative", "training", "design", "technical", "usage", "results"]
    field_name: str = Field(max_length=60)
    flag: Literal["not_available", "not_applicable"] | None = None
    note: str | None = Field(default=None, max_length=500)


class VerifyIn(_In):
    section_code: Literal["basic", "administrative", "training", "design", "technical", "usage", "results"]
    verified: bool = True
