from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .types import UTCInstant


class InterestCategory(StrEnum):
    WALKING = "WALKING"
    READING = "READING"
    EXERCISE = "EXERCISE"
    ART = "ART"
    GAMES = "GAMES"
    MUSIC = "MUSIC"
    GARDENING = "GARDENING"


class InterestGroup(db.Model):
    __tablename__ = "interest_group"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="name"),
        CheckConstraint("length(trim(description)) > 0", name="description"),
        CheckConstraint(
            "category IN ('WALKING','READING','EXERCISE','ART','GAMES','MUSIC','GARDENING')",
            name="category",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    category: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(Text)


class GroupMembership(db.Model):
    __tablename__ = "group_membership"
    __table_args__ = (
        UniqueConstraint("patient_id", "group_id"),
        CheckConstraint("left_at IS NULL OR left_at >= joined_at", name="ordered_dates"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient.id"))
    group_id: Mapped[int] = mapped_column(ForeignKey("interest_group.id"), index=True)
    joined_at = mapped_column(UTCInstant(), nullable=False)
    left_at = mapped_column(UTCInstant(), nullable=True)


class Activity(db.Model):
    __tablename__ = "activity"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="name"),
        CheckConstraint("length(trim(description)) > 0", name="description"),
        CheckConstraint("length(trim(location)) > 0", name="location"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("interest_group.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    starts_at = mapped_column(UTCInstant(), nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(200))
