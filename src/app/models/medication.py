from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .types import UTCInstant


class Prescription(db.Model):
    __tablename__ = "prescription"
    __table_args__ = (
        CheckConstraint("status IN ('PROPOSED','ACTIVE','WITHDRAWN')", name="status"),
        CheckConstraint(
            "(status = 'WITHDRAWN' AND withdrawn_at IS NOT NULL) OR "
            "(status != 'WITHDRAWN' AND withdrawn_at IS NULL)",
            name="withdrawal",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient.id"))
    status: Mapped[str] = mapped_column(String(12), default="PROPOSED", server_default="PROPOSED")
    created_at: Mapped[datetime] = mapped_column(UTCInstant)
    withdrawn_at: Mapped[datetime | None] = mapped_column(UTCInstant)


class PrescriptionRevision(db.Model):
    __tablename__ = "prescription_revision"
    __table_args__ = (
        UniqueConstraint("prescription_id", "revision_number"),
        UniqueConstraint("id", "prescription_id"),
        CheckConstraint("revision_number > 0", name="positive_revision"),
        CheckConstraint("dose > 0", name="positive_dose"),
        CheckConstraint("length(trim(name)) > 0", name="name_not_empty"),
        CheckConstraint("length(trim(dose_unit)) > 0", name="unit_not_empty"),
        CheckConstraint(
            "(valid_from IS NULL AND valid_until IS NULL) OR "
            "(valid_from IS NOT NULL AND (valid_until IS NULL OR valid_until >= valid_from))",
            name="validity",
        ),
        Index(
            "uq_revision_proposed",
            "prescription_id",
            unique=True,
            sqlite_where=text("valid_from IS NULL"),
        ),
        Index(
            "uq_revision_open",
            "prescription_id",
            unique=True,
            sqlite_where=text("valid_from IS NOT NULL AND valid_until IS NULL"),
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    prescription_id: Mapped[int] = mapped_column(ForeignKey("prescription.id"))
    revision_number: Mapped[int] = mapped_column(default=1)
    name: Mapped[str] = mapped_column(String(120))
    dose: Mapped[float] = mapped_column(Float)
    dose_unit: Mapped[str] = mapped_column(String(40))
    valid_from: Mapped[datetime | None] = mapped_column(UTCInstant)
    valid_until: Mapped[datetime | None] = mapped_column(UTCInstant)


class MedicationSchedule(db.Model):
    __tablename__ = "medication_schedule"
    __table_args__ = (
        UniqueConstraint("revision_id", "minute_of_day"),
        CheckConstraint("minute_of_day >= 0 AND minute_of_day < 1440", name="minute_range"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    revision_id: Mapped[int] = mapped_column(ForeignKey("prescription_revision.id"))
    minute_of_day: Mapped[int] = mapped_column()


class MedicationIntake(db.Model):
    __tablename__ = "medication_intake"
    __table_args__ = (
        UniqueConstraint("prescription_id", "scheduled_date", "scheduled_minute"),
        ForeignKeyConstraint(
            ["revision_id", "prescription_id"],
            ["prescription_revision.id", "prescription_revision.prescription_id"],
        ),
        ForeignKeyConstraint(
            ["revision_id", "scheduled_minute"],
            ["medication_schedule.revision_id", "medication_schedule.minute_of_day"],
        ),
        CheckConstraint("scheduled_minute >= 0 AND scheduled_minute < 1440", name="minute_range"),
        CheckConstraint("status IN ('NOT_RECORDED','TAKEN')", name="status"),
        CheckConstraint(
            "(status = 'NOT_RECORDED' AND taken_at IS NULL) OR "
            "(status = 'TAKEN' AND taken_at IS NOT NULL AND taken_at >= scheduled_at)",
            name="result",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    prescription_id: Mapped[int] = mapped_column()
    revision_id: Mapped[int] = mapped_column()
    scheduled_date: Mapped[date] = mapped_column()
    scheduled_minute: Mapped[int] = mapped_column()
    scheduled_at: Mapped[datetime] = mapped_column(UTCInstant)
    status: Mapped[str] = mapped_column(
        String(12), default="NOT_RECORDED", server_default="NOT_RECORDED"
    )
    taken_at: Mapped[datetime | None] = mapped_column(UTCInstant)
