from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .types import UTCInstant


class User(db.Model):
    __tablename__ = "user"
    __table_args__ = (
        CheckConstraint("role IN ('PATIENT', 'DOCTOR')", name="role"),
        CheckConstraint("length(trim(name)) > 0", name="name_not_empty"),
        CheckConstraint("email = lower(email)", name="email_normalized"),
        CheckConstraint(
            "role != 'DOCTOR' OR (phone IS NOT NULL AND length(trim(phone)) > 0)",
            name="doctor_phone_required",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(16))
    birth_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(UTCInstant)
