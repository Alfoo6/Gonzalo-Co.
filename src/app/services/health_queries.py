from sqlalchemy import select

from ..models import Alert, IoTDevice, Measurement, Patient, User


def measurement_views(session, patient_id):
    return [
        dict(id=m.id, value=m.value, unit=m.unit, at=m.measured_at)
        for m in session.scalars(
            select(Measurement)
            .join(IoTDevice, IoTDevice.id == Measurement.device_id)
            .where(IoTDevice.patient_id == patient_id)
            .order_by(Measurement.measured_at.desc(), Measurement.id.desc())
        )
    ]


def alert_views(session, *, patient_id=None, doctor_id=None, clinical=False):
    statement = (
        select(Alert, Measurement.measured_at, Patient.id, User.name)
        .join(Measurement, Measurement.id == Alert.measurement_id)
        .join(IoTDevice, IoTDevice.id == Measurement.device_id)
        .join(Patient, Patient.id == IoTDevice.patient_id)
        .join(User, User.id == Patient.user_id)
    )
    if patient_id is not None:
        statement = statement.where(Patient.id == patient_id)
    if doctor_id is not None:
        statement = statement.where(Patient.doctor_id == doctor_id)
    result = []
    for a, measured_at, pid, name in session.execute(
        statement.order_by(Alert.created_at.desc(), Alert.id.desc())
    ):
        item = dict(
            id=a.id,
            patient_id=pid,
            name=name,
            status=a.status,
            at=a.created_at,
            measured_at=measured_at,
            reviewed_at=a.reviewed_at,
            value=a.value_snapshot,
            unit=a.unit_snapshot,
        )
        if clinical:
            item.update(
                minimum=a.minimum_snapshot,
                maximum=a.maximum_snapshot,
                risk={"LOW": "Baix", "MEDIUM": "Mitjà", "HIGH": "Alt"}[a.risk],
            )
        result.append(item)
    return result


def health_view(session, patient, *, clinical=False):
    device = session.scalar(select(IoTDevice).where(IoTDevice.patient_id == patient.id))
    return dict(
        consent_granted=patient.consent_granted,
        device=dict(id=device.id, connected=device.connection_status == "CONNECTED")
        if device
        else None,
        measurements=measurement_views(session, patient.id),
        alerts=alert_views(session, patient_id=patient.id, clinical=clinical),
    )
