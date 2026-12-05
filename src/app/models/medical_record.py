from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .types import UTCInstant


class MedicalRecord(db.Model):
    __tablename__ = "medical_record"
    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT','PENDING_REVIEW','PENDING_TESTS','VALIDATED')", name="status"
        ),
        CheckConstraint(
            "(status = 'DRAFT' AND submitted_at IS NULL) OR "
            "(status != 'DRAFT' AND submitted_at IS NOT NULL)",
            name="submission",
        ),
        CheckConstraint(
            "(status = 'VALIDATED' AND validated_at IS NOT NULL AND validated_by_id IS NOT NULL) "
            "OR (status != 'VALIDATED' AND validated_at IS NULL AND validated_by_id IS NULL)",
            name="validation",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient.id"), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT", server_default="DRAFT")
    diseases: Mapped[str | None] = mapped_column(Text)
    no_known_diseases: Mapped[bool] = mapped_column(
        Boolean(create_constraint=True, name="no_diseases_bool"), default=False, server_default="0"
    )
    symptoms: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    declared_medication: Mapped[str | None] = mapped_column(Text)
    no_medication: Mapped[bool] = mapped_column(
        Boolean(create_constraint=True, name="no_medication_bool"),
        default=False,
        server_default="0",
    )
    planned_visit_at: Mapped[datetime | None] = mapped_column(UTCInstant)
    data_reviewed: Mapped[bool] = mapped_column(
        Boolean(create_constraint=True, name="data_reviewed_bool"),
        default=False,
        server_default="0",
    )
    medication_reviewed: Mapped[bool] = mapped_column(
        Boolean(create_constraint=True, name="medication_reviewed_bool"),
        default=False,
        server_default="0",
    )
    tests_request: Mapped[str | None] = mapped_column(Text)
    tests_results: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(UTCInstant)
    validated_at: Mapped[datetime | None] = mapped_column(UTCInstant)
    validated_by_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
