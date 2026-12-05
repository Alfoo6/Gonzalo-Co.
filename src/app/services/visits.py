from datetime import UTC, datetime

from sqlalchemy import select

from ..interfaces.visits import VISIT_MODALITIES, VISIT_REASONS
from ..models import MedicalRecord, MedicalVisit, Patient, User
from .errors import InvalidData, InvalidTransition, NotFound
from .medical_records import clean_text, record_for


def request_views(session, *, patient_id=None, doctor_id=None, pending_only=False):
    """Materialized request data; caller authorizes the patient or doctor in this session."""
    statement = (
        select(MedicalVisit, Patient, User)
        .join(MedicalRecord, MedicalRecord.id == MedicalVisit.record_id)
        .join(Patient, Patient.id == MedicalRecord.patient_id)
        .join(User, User.id == Patient.user_id)
        .where(MedicalVisit.purpose == "FOLLOW_UP")
    )
    if patient_id is not None:
        statement = statement.where(Patient.id == patient_id)
    if doctor_id is not None:
        statement = statement.where(
            Patient.doctor_id == doctor_id, MedicalVisit.doctor_id == doctor_id
        )
    if pending_only:
        statement = statement.where(MedicalVisit.status == "REQUESTED")
    items = []
    for visit, patient, user in session.execute(statement.order_by(MedicalVisit.id.desc())):
        items.append(
            dict(
                id=visit.id,
                patient_id=patient.id,
                patient_name=user.name,
                reason=visit.reason,
                reason_label=VISIT_REASONS[visit.reason][0],
                modality=visit.modality,
                modality_label=VISIT_MODALITIES[visit.modality],
                note=visit.request_note,
                response=visit.response_note,
                requested_at=visit.requested_at,
                at=visit.scheduled_at,
                status=visit.status,
            )
        )
    return items


class VisitService:
    def __init__(self, sessions, clock):
        self.sessions, self.clock = sessions, clock

    def request(self, actor_id, patient_id, data):
        """Owner in any record state; persist a request for the assigned doctor only.

        No scheduling or changes to medical record, consent, monitoring or treatment.
        Each explicit submission is a new request; success uses POST/redirect/GET.
        """
        with self.sessions.begin() as session:
            patient, record = record_for(session, actor_id, patient_id, owner=True)
            if type(data.reason) is not str or data.reason not in VISIT_REASONS:
                raise InvalidData({"reason": "Tria el motiu de la visita."})
            if type(data.modality) is not str or data.modality not in VISIT_MODALITIES:
                raise InvalidData({"modality": "Tria com prefereixes parlar amb el metge."})
            note = clean_text(data.note, "note", limit=2000)
            visit = MedicalVisit(
                record_id=record.id,
                doctor_id=patient.doctor_id,
                purpose="FOLLOW_UP",
                status="REQUESTED",
                reason=data.reason,
                modality=data.modality,
                request_note=note,
                requested_at=self.clock.now(),
            )
            session.add(visit)
            session.flush()
            result = visit.id
        return result

    @staticmethod
    def _doctor_request(session, actor_id, visit_id):
        visit = session.get(MedicalVisit, visit_id)
        if visit is None:
            raise NotFound()
        record = session.get(MedicalRecord, visit.record_id)
        record_for(session, actor_id, record.patient_id, doctor=True)
        if visit.purpose != "FOLLOW_UP" or visit.doctor_id != actor_id:
            raise NotFound()
        return visit, record.patient_id

    def get_request(self, actor_id, visit_id):
        """Assigned doctor only; fully loaded request for the scheduling screen."""
        with self.sessions() as session:
            _, patient_id = self._doctor_request(session, actor_id, visit_id)
            return next(
                i for i in request_views(session, patient_id=patient_id) if i["id"] == visit_id
            )

    def schedule(self, actor_id, visit_id, data):
        """Assigned doctor + pending request + future aware datetime → scheduled visit.

        Same response/date retry preserves the visit. A different second response
        is rejected; no rescheduling subsystem or change to the initial workflow.
        """
        with self.sessions.begin() as session:
            visit, _ = self._doctor_request(session, actor_id, visit_id)
            at = data.scheduled_at
            if not isinstance(at, datetime) or at.tzinfo is None or at.utcoffset() is None:
                raise InvalidData({"scheduled_at": "Tria una data i hora vàlides."})
            at = at.astimezone(UTC)
            response = clean_text(data.response_note, "response_note", limit=2000)
            if visit.status == "SCHEDULED" and (visit.scheduled_at, visit.response_note) == (
                at,
                response,
            ):
                return
            if visit.status != "REQUESTED":
                raise InvalidTransition()
            if at <= self.clock.now():
                raise InvalidData({"scheduled_at": "Tria una data i hora futures."})
            visit.status, visit.scheduled_at, visit.response_note = "SCHEDULED", at, response
