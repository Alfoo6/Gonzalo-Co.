import math

from sqlalchemy import select

from ..models import ConsentEvent, IoTDevice, Threshold, VitalSign
from .access import AccessPolicy
from .errors import InvalidData, NotFound, PreconditionFailed
from .medical_records import record_for


def validate_threshold(data):
    if (
        type(data.minimum) not in (int, float)
        or type(data.maximum) not in (int, float)
        or not math.isfinite(data.minimum)
        or not math.isfinite(data.maximum)
        or not 0 < data.minimum < data.maximum
    ):
        raise InvalidData({"minimum": "Els límits han de ser finits i complir 0 < mínim < màxim."})
    if data.risk not in {"LOW", "MEDIUM", "HIGH"}:
        raise InvalidData({"risk": "Tria un nivell de risc vàlid."})


class MonitoringService:
    """Explicit, independent consent/connection/activation; never auto-reactivate."""

    def __init__(self, sessions, clock):
        self.sessions = sessions
        self.clock = clock

    def set_consent(self, actor_id, patient_id, granted: bool):
        """Owner only. Withdrawal stops monitoring, preserving all history."""
        with self.sessions.begin() as session:
            patient = AccessPolicy.require_patient_owner(session, actor_id, patient_id)
            require_bool(granted)
            if patient.consent_granted != granted:
                session.add(
                    ConsentEvent(
                        patient_id=patient_id,
                        action="GRANTED" if granted else "WITHDRAWN",
                        occurred_at=self.clock.now(),
                    )
                )
                patient.consent_granted = granted
            if not granted:
                patient.monitoring_active = False

    def set_active(self, actor_id, patient_id, enabled: bool):
        """Owner only; activation requires every current prerequisite."""
        with self.sessions.begin() as session:
            patient = AccessPolicy.require_patient_owner(session, actor_id, patient_id)
            require_bool(enabled)
            if enabled:
                activation_context(session, actor_id, patient_id)
            patient.monitoring_active = enabled

    def set_connection(self, actor_id, device_id, connected: bool):
        """Assigned doctor only. Reconnection never activates monitoring."""
        with self.sessions.begin() as session:
            device = session.get(IoTDevice, device_id)
            if not device:
                raise NotFound()
            patient = AccessPolicy.require_assigned_doctor(session, actor_id, device.patient_id)
            require_bool(connected)
            device.connection_status = "CONNECTED" if connected else "DISCONNECTED"
            if not connected:
                patient.monitoring_active = False

    def configure_threshold(self, actor_id, patient_id, vital_sign_id, data):
        """Metge assignat + revisió/aprovat; actualitza l'únic interval cardíac.

        MEDICAL és el destinatari implícit. Les variants externes S resten pendents.
        """
        with self.sessions.begin() as session:
            record_for(
                session, actor_id, patient_id, doctor=True, states={"PENDING_REVIEW", "VALIDATED"}
            )
            sign = session.get(VitalSign, vital_sign_id)
            if not sign or sign.code != "CARDIAC" or sign.unit != "bpm":
                raise NotFound()
            validate_threshold(data)
            threshold = session.scalar(
                select(Threshold).where(
                    Threshold.patient_id == patient_id, Threshold.vital_sign_id == sign.id
                )
            )
            if threshold is None:
                threshold = Threshold(patient_id=patient_id, vital_sign_id=sign.id)
                session.add(threshold)
            threshold.minimum, threshold.maximum, threshold.risk = (
                data.minimum,
                data.maximum,
                data.risk,
            )


def require_bool(value):
    if type(value) is not bool:
        raise InvalidData({"state": "Tria una acció vàlida."})


def activation_context(session, actor_id, patient_id, *, doctor=False):
    """Shared guards, evaluated inside the same transaction as the write."""
    patient, record = record_for(session, actor_id, patient_id, doctor=doctor)
    if record.status != "VALIDATED":
        raise PreconditionFailed("El metge ha de validar primer el teu registre.")
    if not patient.consent_granted:
        raise PreconditionFailed("Cal donar permís abans d'activar el seguiment.")
    device = session.scalar(select(IoTDevice).where(IoTDevice.patient_id == patient_id))
    if not device or device.connection_status != "CONNECTED":
        raise PreconditionFailed("El rellotge simulat està desconnectat. Consulta el teu metge.")
    sign = session.scalar(select(VitalSign).where(VitalSign.code == "CARDIAC"))
    threshold = (
        session.scalar(
            select(Threshold).where(
                Threshold.patient_id == patient_id,
                Threshold.vital_sign_id == sign.id,
            )
        )
        if sign
        else None
    )
    if not threshold or sign.unit != "bpm":
        raise PreconditionFailed("El metge ha de preparar el seguiment abans d'activar-lo.")
    validate_threshold(threshold)
    return patient, device, sign, threshold
