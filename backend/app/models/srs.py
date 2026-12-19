"""Requirements document (SRS) and storyboard (release 2.0.0, batch 3 = process 2, steps 2-3).

- srs_documents: one row per SRS version of a scenario card. draft -> approved -> superseded. An approved (or
  superseded) version is IMMUTABLE: the server refuses every edit, even from an administrator. Any change after
  approval creates a new draft version (version_no + 1, based_on_id -> the version it was copied from).
  The SRS lock is independent from the card's data_status (re-opening the card does not unlock an SRS).
- srs_sections: the document's sections. Codes and titles come from the configurable reference list
  `srs_section` at the time the version is created (the title is copied, so renaming a definition later does
  not change an approved document).
- srs_scenes: frozen copy of the storyboard (scenario_scenes) taken when the version is approved, with the
  SHA-256 of each scene image. scenario_scenes stays the working storyboard.
Approval stores the closed requirements-approval meeting and the SHA-256 of its signed minutes.
change_req_id (nullable) is reserved for batch 4 (change requests).
Constraint and index names are explicit and <= 30 characters (Oracle portability).
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.models.base import AuditMixin, Base, UUIDPrimaryKey

SRS_STATUSES = ("draft", "approved", "superseded")


def _fk(target: str, name: str):
    return ForeignKey(target, name=conv(name))


class SrsDocument(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "srs_documents"
    __table_args__ = (
        CheckConstraint("status IN ('draft','approved','superseded')", name=conv("ck_srs_doc_status")),
        CheckConstraint("language IN ('ar', 'en')", name=conv("ck_srs_doc_language")),
        UniqueConstraint("scenario_id", "version_no", name=conv("uq_srs_doc_version")),
        Index("ix_srs_doc_change_req", "change_req_id"),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, _fk("scenarios.id", "fk_srs_doc_scenario"), nullable=False)
    change_req_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, _fk("improvement_opportunities.id", "fk_srs_doc_change_req"))
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="draft", server_default="draft")
    based_on_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("srs_documents.id", "fk_srs_doc_based_on"))
    change_summary: Mapped[str | None] = mapped_column(Text)
    last_edit_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("users.id", "fk_srs_doc_last_edit"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("users.id", "fk_srs_doc_approved_by"))
    approval_mtg_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("scenario_meetings.id", "fk_srs_doc_mtg"))
    minutes_att_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("attachments.id", "fk_srs_doc_minutes"))
    minutes_sha256: Mapped[str | None] = mapped_column(String(64))
    entity_approver: Mapped[str | None] = mapped_column(String(310))
    content_sha256: Mapped[str | None] = mapped_column(String(64))
    self_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    self_appr_reason: Mapped[str | None] = mapped_column(Text)
    sod_mode: Mapped[str | None] = mapped_column(String(10))
    language: Mapped[str | None] = mapped_column(String(2))  # 2.1.0: "ar" or "en" (None = before 2.1.0: "en")


class SrsSection(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "srs_sections"
    __table_args__ = (
        UniqueConstraint("srs_id", "section_code", name=conv("uq_srs_sec_code")),
        Index("ix_srs_sec_doc", "srs_id", "sort_order"),
    )

    srs_id: Mapped[uuid.UUID] = mapped_column(Uuid, _fk("srs_documents.id", "fk_srs_sec_doc"), nullable=False)
    section_code: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    title_en: Mapped[str | None] = mapped_column(String(200))
    body: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class SrsScene(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "srs_scenes"
    __table_args__ = (Index("ix_srs_scene_doc", "srs_id", "sort_order"),)

    srs_id: Mapped[uuid.UUID] = mapped_column(Uuid, _fk("srs_documents.id", "fk_srs_scene_doc"), nullable=False)
    source_scene_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # scenario_scenes.id at approval (no FK)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    interactions: Mapped[str | None] = mapped_column(Text)
    decision_points: Mapped[str | None] = mapped_column(Text)
    feedback: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    image_att_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("attachments.id", "fk_srs_scene_image"))
    image_sha256: Mapped[str | None] = mapped_column(String(64))
