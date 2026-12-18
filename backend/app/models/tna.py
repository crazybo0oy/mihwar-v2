"""Training needs analysis (TNA) document (release 2.1.0).

- tna_documents: one row per TNA version of a design-request card. draft -> approved -> superseded. An approved
  (or superseded) version is IMMUTABLE; any change after approval = a new draft version copied from the latest.
- tna_sections: the document's sections (fixed structure defined in app.services.tna.SECTIONS; the title is
  copied into each version so a later rename never changes an approved document).
Approval stores the requesting entity's representative (paper signature on the printed copy) and a SHA-256 of
the frozen content. Constraint and index names are explicit and <= 30 characters (Oracle portability).
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.models.base import AuditMixin, Base, UUIDPrimaryKey

TNA_STATUSES = ("draft", "approved", "superseded")


def _fk(target: str, name: str):
    return ForeignKey(target, name=conv(name))


class TnaDocument(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "tna_documents"
    __table_args__ = (
        CheckConstraint("status IN ('draft','approved','superseded')", name=conv("ck_tna_doc_status")),
        UniqueConstraint("scenario_id", "version_no", name=conv("uq_tna_doc_version")),
    )

    scenario_id: Mapped[uuid.UUID] = mapped_column(Uuid, _fk("scenarios.id", "fk_tna_doc_scenario"), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="draft", server_default="draft")
    based_on_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("tna_documents.id", "fk_tna_doc_based_on"))
    change_summary: Mapped[str | None] = mapped_column(Text)
    last_edit_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("users.id", "fk_tna_doc_last_edit"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, _fk("users.id", "fk_tna_doc_approved_by"))
    entity_approver: Mapped[str | None] = mapped_column(String(310))
    content_sha256: Mapped[str | None] = mapped_column(String(64))
    self_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    self_appr_reason: Mapped[str | None] = mapped_column(Text)
    sod_mode: Mapped[str | None] = mapped_column(String(10))


class TnaSection(UUIDPrimaryKey, AuditMixin, Base):
    __tablename__ = "tna_sections"
    __table_args__ = (
        UniqueConstraint("tna_id", "section_code", name=conv("uq_tna_sec_code")),
        Index("ix_tna_sec_doc", "tna_id", "sort_order"),
    )

    tna_id: Mapped[uuid.UUID] = mapped_column(Uuid, _fk("tna_documents.id", "fk_tna_sec_doc"), nullable=False)
    section_code: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
