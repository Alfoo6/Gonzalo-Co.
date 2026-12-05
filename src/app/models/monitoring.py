from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .types import UTCInstant


class VitalSign(db.Model):
    __tablename__ = "vital_sign"
    __table_args__ = (UniqueConstraint("id", "unit"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    unit: Mapped[str] = mapped_column(String(16))
    integer_only: Mapped[bool] = mapped_column(
        Boolean(create_constraint=True, name="integer_bool"), default=False, server_default="0"
    )
    domain_min: Mapped[float | None] = mapped_column(Float)
    domain_max: Mapped[float | None] = mapped_column(Float)


class Threshold(db.Model):
    __tablename__ = "threshold"
    __table_args__ = (
        UniqueConstraint("patient_id", "vital_sign_id"),
        CheckConstraint("minimum < maximum", name="ordered_interval"),
        CheckConstraint("risk IN ('LOW','MEDIUM','HIGH')", name="risk"),
        CheckConstraint("notify_emergency = 0 OR risk = 'HIGH'", name="emergency_high"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient.id"))
    vital_sign_id: Mapped[int] = mapped_column(ForeignKey("vital_sign.id"))
    minimum: Mapped[float] = mapped_column(Float)
    maximum: Mapped[float] = mapped_column(Float)
    risk: Mapped[str] = mapped_column(String(6))
    notify_caregiver: Mapped[bool] = mapped_column(
        Boolean(create_constraint=True, name="caregiver_bool"), default=False, server_default="0"
    )
    notify_emergency: Mapped[bool] = mapped_column(
        Boolean(create_constraint=True, name="emergency_bool"), default=False, server_default="0"
    )


class ConsentEvent(db.Model):
    __tablename__ = "consent_event"
    __table_args__ = (CheckConstraint("action IN ('GRANTED','WITHDRAWN')", name="action"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient.id"))
    action: Mapped[str] = mapped_column(String(9))
    occurred_at: Mapped[datetime] = mapped_column(UTCInstant)


class IoTDevice(db.Model):
    __tablename__ = "iot_device"
    __table_args__ = (
        CheckConstraint("connection_status IN ('CONNECTED','DISCONNECTED')", name="connection"),
        CheckConstraint("length(trim(serial)) > 0 AND length(trim(name)) > 0", name="names"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient.id"), unique=True)
    serial: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    connection_status: Mapped[str] = mapped_column(String(12), default="DISCONNECTED")


class Measurement(db.Model):
    __tablename__ = "measurement"
    __table_args__ = (
        ForeignKeyConstraint(["vital_sign_id", "unit"], ["vital_sign.id", "vital_sign.unit"]),
        CheckConstraint("simulation_mode IN ('NORMAL','OUTSIDE')", name="simulation_mode"),
        CheckConstraint("measured_at <= received_at", name="not_future"),
        CheckConstraint("typeof(value) IN ('real','integer')", name="numeric_value"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(String(36), unique=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("iot_device.id"), index=True)
    vital_sign_id: Mapped[int] = mapped_column()
    simulation_mode: Mapped[str] = mapped_column(String(7))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(16))
    measured_at: Mapped[datetime] = mapped_column(UTCInstant, index=True)
    received_at: Mapped[datetime] = mapped_column(UTCInstant)
