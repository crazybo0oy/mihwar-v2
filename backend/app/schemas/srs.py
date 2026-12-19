"""Input schemas for the requirements document (SRS) and storyboard (2.0.0-b3)."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from app.schemas.scenarios import SceneIn, Versioned, _In, _limit


class SrsCreate(_In):
    change_summary: str | None = _limit(5000)
    language: Literal["ar", "en"] | None = None  # 2.1.0: None = the previous version's language, else the setting


class SrsSectionIn(_In):
    section_code: str = Field(min_length=1, max_length=60)
    body: str | None = _limit(100_000)


class SrsUpdate(Versioned):
    change_summary: str | None = _limit(5000)
    sections: list[SrsSectionIn] = Field(default_factory=list, max_length=100)


class SrsApprove(Versioned):
    meeting_id: UUID | None = None  # 2.1.0: optional (personal use); when given it must be a closed approval meeting
    entity_approver: str | None = _limit(300)
    self_approval_reason: str | None = _limit(2000)


class StoryboardIn(Versioned):
    """version = current version of the design tab (the scene list belongs to it)."""
    scenes: list[SceneIn] = Field(default_factory=list, max_length=200)


class SrsDocSettingsIn(_In):
    """2.1.0: texts of the SRS cover and approval page (system_settings group "srs")."""
    srs_org_name: str | None = _limit(200)
    srs_center_name: str | None = _limit(200)
    srs_dept_name: str | None = _limit(200)
    srs_doc_title: str | None = _limit(200)
    srs_approval_text: str | None = _limit(2000)
    srs_signatories: str | None = _limit(600)
    srs_language: str | None = _limit(2)


# ------------------------------------------------------------------ 2.1.0: complete scenario file (Word)
class DossierBlock(_In):
    t: Literal["sec", "kv", "box", "grid", "dec", "sigs", "note", "gantt"]
    text: str | None = Field(None, max_length=20000)
    heads: list[Annotated[str, Field(max_length=300)]] = Field(default_factory=list, max_length=12)
    rows: list[list[Annotated[str | None, Field(max_length=20000)]]] = Field(default_factory=list, max_length=500)
    on: list[bool] = Field(default_factory=list, max_length=12)


class DossierPart(_In):
    title: str = Field(max_length=300)
    kicker: str | None = Field(None, max_length=300)
    blocks: list[DossierBlock] = Field(default_factory=list, max_length=400)


class DossierIn(_In):
    parts: list[DossierPart] = Field(default_factory=list, max_length=40)
    srs_id: UUID | None = None
    kind: Literal["complete", "study"] = "complete"  # 2.1.0: "study" = the request study document


class TnaCreate(_In):
    """2.1.0: training needs analysis (TNA) document."""
    change_summary: str | None = _limit(5000)


class TnaUpdate(Versioned):
    change_summary: str | None = _limit(5000)
    sections: list[SrsSectionIn] = Field(default_factory=list, max_length=30)


class TnaApprove(Versioned):
    entity_approver: str | None = _limit(300)
    self_approval_reason: str | None = _limit(2000)
