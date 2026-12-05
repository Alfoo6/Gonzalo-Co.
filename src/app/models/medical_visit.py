from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .types import UTCInstant


class MedicalVisit(db.Model):
    __tablename__ = "medical_visit"
    __table_args__ = (
        CheckConstraint("status IN ('REQUESTED','SCHEDULED','COMPLETED')", name="status"),
        CheckConstraint("purpose IN ('INITIAL','FOLLOW_UP')", name="purpose"),
        CheckConstraint("modality IN ('VIDEO','IN_PERSON')", name="modality"),
        CheckConstraint("is_simulated = 1", name="simulated_only"),
        CheckConstraint(
            "(status = 'REQUESTED' AND scheduled_at IS NULL AND completed_at IS NULL) OR "
            "(status = 'SCHEDULED' AND scheduled_at IS NOT NULL AND completed_at IS NULL) OR "
            "(status = 'COMPLETED' AND scheduled_at IS NOT NULL AND completed_at IS NOT NULL)",
            name="completion",
        ),
        CheckConstraint(
            "(purpose = 'INITIAL' AND status != 'REQUESTED' AND reason IS NULL "
            "AND requested_at IS NULL AND request_note IS NULL AND response_note IS NULL "
            "AND modality = 'VIDEO') OR "
            "(purpose = 'FOLLOW_UP' AND requested_at IS NOT NULL AND reason IS NOT NULL "
            "AND reason IN ('GENERAL','MEDICATION','UNWELL','OTHER') "
            "AND (status != 'REQUESTED' OR response_note IS NULL) "
            "AND (scheduled_at IS NULL OR scheduled_at > requested_at))",
            name="request_details",
        ),
        Index(
            "uq_visit_scheduled",
            "record_id",
            unique=True,
            sqlite_where=text("status = 'SCHEDULED' AND purpose = 'INITIAL'"),
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    record_id: Mapped[int] = mapped_column(ForeignKey("medical_record.id"))
    doctor_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    scheduled_at: Mapped[datetime | None] = mapped_column(UTCInstant)
    status: Mapped[str] = mapped_column(String(12), default="SCHEDULED", server_default="SCHEDULED")
    completed_at: Mapped[datetime | None] = mapped_column(UTCInstant)
    purpose: Mapped[str] = mapped_column(String(12), default="INITIAL", server_default="INITIAL")
    reason: Mapped[str | None] = mapped_column(String(12))
    modality: Mapped[str] = mapped_column(String(12), default="VIDEO", server_default="VIDEO")
    request_note: Mapped[str | None] = mapped_column(Text)
    response_note: Mapped[str | None] = mapped_column(Text)
    requested_at: Mapped[datetime | None] = mapped_column(UTCInstant)
    is_simulated: Mapped[bool] = mapped_column(
        Boolean(create_constraint=True, name="simulated_bool"), default=True, server_default="1"
    )
