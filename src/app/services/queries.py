from dataclasses import asdict

from sqlalchemy import select

from ..models import (
    MedicalRecord,
    MedicalVisit,
    MedicationSchedule,
    Patient,
    Prescription,
    PrescriptionRevision,
    Threshold,
    User,
    VitalSign,
)
from ..models.enums import Role
from .access import AccessPolicy
from .errors import Forbidden, NotFound
from .health_queries import alert_views, health_view
from .medical_records import record_data, record_for
from .visits import request_views

STATUS_LABELS = {
    "DRAFT": "Esborrany",
    "PENDING_REVIEW": "Pendent de revisió mèdica",
    "PENDING_TESTS": "Pendent de proves",
    "VALIDATED": "Validat pel metge",
}


class QueryService:
    """Consultes autoritzades, sense escriptures ni objectes ORM fora de sessió."""

    def __init__(self, sessions):
        self.sessions = sessions

    def own_patient_id(self, actor_id):
        with self.sessions() as session:
            actor = AccessPolicy.require_user(session, actor_id)
            if actor.role != Role.PATIENT:
                raise Forbidden()
            patient_id = session.scalar(select(Patient.id).where(Patient.user_id == actor.id))
            if patient_id is None:
                raise NotFound()
            return patient_id

    def require_prescription(self, actor_id, patient_id, prescription_id):
        """Comprova la ruta també per retirades; permet repetir withdraw amb seguretat."""
        with self.sessions() as session:
            AccessPolicy.require_assigned_doctor(session, actor_id, patient_id)
            prescription = session.get(Prescription, prescription_id)
            if prescription is None or prescription.patient_id != patient_id:
                raise NotFound()

    def dashboard(self, actor_id):
        with self.sessions() as session:
            if AccessPolicy.require_user(session, actor_id).role != Role.DOCTOR:
                raise Forbidden()
            patients = [
                dict(id=p.id, name=u.name, status=r.status, label=STATUS_LABELS[r.status])
                for p, u, r in session.execute(
                    select(Patient, User, MedicalRecord)
                    .join(User, User.id == Patient.user_id)
                    .join(MedicalRecord, MedicalRecord.patient_id == Patient.id)
                    .where(Patient.doctor_id == actor_id)
                    .order_by(User.name)
                )
            ]
            return dict(
                patients=patients,
                total=len(patients),
                pending=sum(p["status"] in {"PENDING_REVIEW", "PENDING_TESTS"} for p in patients),
                visit_requests=request_views(session, doctor_id=actor_id, pending_only=True),
                alerts=alert_views(session, doctor_id=actor_id, clinical=True),
            )

    def patient_view(self, actor_id, patient_id, *, doctor=False):
        with self.sessions() as session:
            patient, record = record_for(session, actor_id, patient_id, doctor=doctor)
            is_doctor = session.get(User, actor_id).role == Role.DOCTOR
            data = asdict(record_data(record))
            data.update(
                id=record.id,
                status=record.status,
                label=STATUS_LABELS[record.status],
                data_reviewed=record.data_reviewed,
                medication_reviewed=record.medication_reviewed,
                tests_request=record.tests_request,
                tests_results=record.tests_results,
                validated_at=record.validated_at,
                submitted_at=record.submitted_at,
            )
            if not is_doctor:
                data["label"] = {
                    "DRAFT": "Per completar",
                    "PENDING_REVIEW": "El metge l'està revisant",
                    "PENDING_TESTS": "El metge necessita més informació",
                    "VALIDATED": "Validat pel metge",
                }[record.status]
            visits = [
                dict(id=v.id, at=v.scheduled_at, status=v.status, completed_at=v.completed_at)
                for v in session.scalars(
                    select(MedicalVisit)
                    .where(MedicalVisit.record_id == record.id, MedicalVisit.purpose == "INITIAL")
                    .order_by(MedicalVisit.id.desc())
                )
            ]
            prescriptions = []
            for p, r in session.execute(
                select(Prescription, PrescriptionRevision)
                .join(PrescriptionRevision, PrescriptionRevision.prescription_id == Prescription.id)
                .where(
                    Prescription.patient_id == patient_id,
                    Prescription.status != "WITHDRAWN",
                    PrescriptionRevision.valid_until.is_(None),
                )
                .order_by(Prescription.id)
            ):
                if not is_doctor and p.status != "ACTIVE":
                    continue
                minutes = tuple(
                    session.scalars(
                        select(MedicationSchedule.minute_of_day)
                        .where(MedicationSchedule.revision_id == r.id)
                        .order_by(MedicationSchedule.minute_of_day)
                    )
                )
                prescriptions.append(
                    dict(
                        id=p.id,
                        status=p.status,
                        name=r.name,
                        dose=r.dose,
                        dose_unit=r.dose_unit,
                        minutes=minutes,
                        hours=", ".join(f"{m // 60:02d}:{m % 60:02d}" for m in minutes),
                        valid_from=r.valid_from,
                    )
                )
            sign = session.scalar(select(VitalSign).where(VitalSign.code == "CARDIAC"))
            history = []
            if is_doctor:
                for p, r in session.execute(
                    select(Prescription, PrescriptionRevision)
                    .join(
                        PrescriptionRevision,
                        PrescriptionRevision.prescription_id == Prescription.id,
                    )
                    .where(
                        Prescription.patient_id == patient_id,
                        PrescriptionRevision.valid_from.is_not(None),
                    )
                    .order_by(Prescription.id, PrescriptionRevision.revision_number.desc())
                ):
                    minutes = list(
                        session.scalars(
                            select(MedicationSchedule.minute_of_day)
                            .where(MedicationSchedule.revision_id == r.id)
                            .order_by(MedicationSchedule.minute_of_day)
                        )
                    )
                    history.append(
                        dict(
                            prescription_id=p.id,
                            number=r.revision_number,
                            name=r.name,
                            dose=r.dose,
                            dose_unit=r.dose_unit,
                            valid_from=r.valid_from,
                            valid_until=r.valid_until,
                            withdrawn=p.status == "WITHDRAWN",
                            hours=", ".join(f"{m // 60:02d}:{m % 60:02d}" for m in minutes),
                        )
                    )
            threshold = (
                session.scalar(
                    select(Threshold).where(
                        Threshold.patient_id == patient_id, Threshold.vital_sign_id == sign.id
                    )
                )
                if sign
                else None
            )
            return dict(
                **health_view(session, patient, clinical=is_doctor),
                patient_id=patient_id,
                name=session.get(User, patient.user_id).name,
                doctor_name=session.get(User, patient.doctor_id).name,
                record=data,
                visits=visits,
                visit_requests=request_views(session, patient_id=patient_id),
                prescriptions=prescriptions,
                treatment_history=history,
                sign_id=sign.id if sign else None,
                threshold=dict(
                    minimum=threshold.minimum, maximum=threshold.maximum, risk=threshold.risk
                )
                if threshold
                else None,
                monitoring_active=patient.monitoring_active,
            )
