import math
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..interfaces.wearable import MeasurementEvent, MeasurementResult, WearableSimulator
from ..models import Alert, IoTDevice, Measurement
from .access import AccessPolicy
from .errors import Conflict, InvalidData, NotFound, PreconditionFailed
from .monitoring import activation_context


def validate_identity(event_id, mode):
    try:
        if not isinstance(event_id, str) or str(UUID(event_id)) != event_id:
            raise ValueError()
    except (ValueError, AttributeError, TypeError):
        raise InvalidData({"event_id": "Identificador de demostració invàlid."}) from None
    if mode not in {"NORMAL", "OUTSIDE"}:
        raise InvalidData({"mode": "Tria una simulació vàlida."})


def event_data(measurement):
    return MeasurementEvent(
        **{name: getattr(measurement, name) for name in MeasurementEvent.__dataclass_fields__}
    )


class MeasurementService:
    def __init__(self, sessions, clock, simulator: WearableSimulator, alerts):
        self.sessions, self.clock = sessions, clock
        self.simulator, self.alerts = simulator, alerts

    def _context(self, session, actor_id, patient_id, device_id, sign_id):
        AccessPolicy.require_assigned_doctor(session, actor_id, patient_id)
        device = session.get(IoTDevice, device_id)
        if not device or device.patient_id != patient_id:
            raise NotFound()
        patient, device, sign, threshold = activation_context(
            session, actor_id, patient_id, doctor=True
        )
        if sign.id != sign_id:
            raise NotFound()
        if not patient.monitoring_active:
            raise PreconditionFailed("El pacient ha d'activar explícitament el seguiment.")
        return patient, sign, threshold

    def simulate(self, actor_id, patient_id, command):
        """Generate manually, persist atomically; identical commands reuse the event.

        All guards run again on retry. Only a specific UUID collision can be
        recovered after rollback, with fresh authorization in a new transaction.
        """
        try:
            return self._simulate(actor_id, patient_id, command)
        except IntegrityError:
            return self._simulate(actor_id, patient_id, command, existing_only=True)

    def _simulate(self, actor_id, patient_id, command, *, existing_only=False):
        with self.sessions.begin() as session:
            patient, sign, threshold = self._context(
                session, actor_id, patient_id, command.device_id, command.vital_sign_id
            )
            validate_identity(command.event_id, command.mode)
            existing = session.scalar(
                select(Measurement).where(Measurement.event_id == command.event_id)
            )
            if existing:
                if (existing.device_id, existing.vital_sign_id, existing.simulation_mode) != (
                    command.device_id,
                    command.vital_sign_id,
                    command.mode,
                ):
                    raise Conflict()
                return self._record_in_session(
                    session, event_data(existing), patient, threshold, self.clock.now()
                )
            if existing_only:
                raise Conflict()
            now = self.clock.now()
            event = self.simulator.generate(command, sign, threshold, now)
            return self._record_in_session(session, event, patient, threshold, now)

    def record(self, actor_id, event):
        """Internal ingestion contract; deliberately no external HTTP endpoint."""
        try:
            return self._record(actor_id, event)
        except IntegrityError:
            return self._record(actor_id, event, existing_only=True)

    def _record(self, actor_id, event, *, existing_only=False):
        with self.sessions.begin() as session:
            device = session.get(IoTDevice, event.device_id)
            if not device:
                raise NotFound()
            patient, _, threshold = self._context(
                session, actor_id, device.patient_id, event.device_id, event.vital_sign_id
            )
            if existing_only and not session.scalar(
                select(Measurement.id).where(Measurement.event_id == event.event_id)
            ):
                raise Conflict()
            return self._record_in_session(session, event, patient, threshold, self.clock.now())

    def _record_in_session(self, session, event, patient, threshold, now):
        validate_identity(event.event_id, event.simulation_mode)
        if (
            type(event.value) not in (int, float)
            or not math.isfinite(event.value)
            or event.value <= 0
            or event.unit != "bpm"
        ):
            raise InvalidData({"value": "Cal un valor finit positiu en bpm."})
        if (
            not isinstance(event.measured_at, datetime)
            or event.measured_at.tzinfo is None
            or event.measured_at.utcoffset() is None
            or event.measured_at > now
        ):
            raise InvalidData({"measured_at": "La data ha de tenir zona i no pot ser futura."})
        existing = session.scalar(select(Measurement).where(Measurement.event_id == event.event_id))
        if existing:
            if event_data(existing) != event:
                raise Conflict()
            alert_ids = tuple(
                session.scalars(
                    select(Alert.id).where(Alert.measurement_id == existing.id).order_by(Alert.id)
                )
            )
            return MeasurementResult(existing.id, existing.value, existing.unit, alert_ids, True)
        measurement = Measurement(
            **{name: getattr(event, name) for name in MeasurementEvent.__dataclass_fields__},
            received_at=now,
        )
        session.add(measurement)
        session.flush()
        alert_ids = self.alerts.build_for_measurement(
            session, measurement, threshold, patient.doctor_id, now
        )
        session.flush()
        return MeasurementResult(
            measurement.id, measurement.value, measurement.unit, alert_ids, False
        )
