from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .types import UTCInstant


class Alert(db.Model):
    """Immutable evaluation snapshot; only the review fields can change."""

    __tablename__ = "alert"
    __table_args__ = (
        UniqueConstraint("measurement_id", "kind"),
        CheckConstraint("kind = 'MEDICAL'", name="kind"),
        CheckConstraint("risk IN ('LOW','MEDIUM','HIGH')", name="risk"),
        CheckConstraint("minimum_snapshot < maximum_snapshot", name="ordered_interval"),
        CheckConstraint(
            "(status = 'PENDING' AND reviewed_at IS NULL AND reviewed_by_id IS NULL) OR "
            "(status = 'REVIEWED' AND reviewed_at IS NOT NULL AND reviewed_by_id IS NOT NULL)",
            name="review_state",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    measurement_id: Mapped[int] = mapped_column(ForeignKey("measurement.id"))
    kind: Mapped[str] = mapped_column(String(9), default="MEDICAL")
    risk: Mapped[str] = mapped_column(String(6))
    status: Mapped[str] = mapped_column(String(8), default="PENDING")
    value_snapshot: Mapped[float] = mapped_column(Float)
    unit_snapshot: Mapped[str] = mapped_column(String(16))
    minimum_snapshot: Mapped[float] = mapped_column(Float)
    maximum_snapshot: Mapped[float] = mapped_column(Float)
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCInstant)
    doctor_recipient_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCInstant)
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))


class Notification(db.Model):
    __tablename__ = "notification"
    __table_args__ = (
        CheckConstraint("channel = 'IN_APP'", name="channel"),
        CheckConstraint("is_simulated = 1", name="simulated_only"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("alert.id"), unique=True)
    channel: Mapped[str] = mapped_column(String(6))
    recipient_label: Mapped[str] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCInstant)
    is_simulated: Mapped[bool] = mapped_column(
        Boolean(create_constraint=True, name="simulated_bool"), default=True
    )
