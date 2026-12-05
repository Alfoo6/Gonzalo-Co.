from dataclasses import asdict
from datetime import datetime

from sqlalchemy import select

from ..interfaces.medical import RecordData
from ..models import (
    MedicalRecord,
    MedicalVisit,
    MedicationSchedule,
    Prescription,
    PrescriptionRevision,
    Threshold,
    VitalSign,
)
from ..models.enums import RecordStatus
from .access import AccessPolicy
from .errors import InvalidData, InvalidTransition, NotFound, PreconditionFailed


def record_for(session, actor_id, patient_id, *, doctor=False, owner=False, states=None):
    policy = (
        AccessPolicy.require_assigned_doctor
        if doctor
        else AccessPolicy.require_patient_owner
        if owner
        else AccessPolicy.require_patient_access
    )
    patient = policy(session, actor_id, patient_id)
    record = session.scalar(select(MedicalRecord).where(MedicalRecord.patient_id == patient.id))
    if record is None:
        raise NotFound()
    if states is not None and record.status not in states:
        raise InvalidTransition()
    return patient, record


def clean_text(value, field, *, required=False, limit=10000):
    if value is not None and not isinstance(value, str):
        raise InvalidData({field: "Escriu un text vàlid."})
    value = (value or "").strip() or None
    if (required and not value) or (value and len(value) > limit):
        raise InvalidData({field: f"Escriu un text d'entre 1 i {limit} caràcters."})
    return value


def clean_record(data, *, complete=False):
    values = asdict(data)
    errors = {}
    for field in ("diseases", "symptoms", "notes", "declared_medication"):
        values[field] = clean_text(values[field], field)
    for field in ("no_known_diseases", "no_medication"):
        if type(values[field]) is not bool:
            errors[field] = "Indica una opció vàlida."
    for text, absent in (
        ("diseases", "no_known_diseases"),
        ("declared_medication", "no_medication"),
    ):
        if values[text] and values[absent]:
            errors[text] = "Escriu la informació o indica'n l'absència, però no totes dues."
        elif complete and not values[text] and not values[absent]:
            errors[text] = "Completa la declaració o indica'n explícitament l'absència."
    at = values["planned_visit_at"]
    if at is not None and (
        not isinstance(at, datetime) or at.tzinfo is None or at.utcoffset() is None
    ):
        errors["planned_visit_at"] = "La data i l'hora de visita no són vàlides."
    if errors:
        raise InvalidData(errors)
    return RecordData(**values)


def record_data(record):
    return RecordData(**{name: getattr(record, name) for name in RecordData.__dataclass_fields__})


def apply_record(record, data):
    for name, value in asdict(data).items():
        setattr(record, name, value)


def proposed_revisions(session, patient_id):
    return list(
        session.scalars(
            select(PrescriptionRevision)
            .join(Prescription)
            .where(Prescription.patient_id == patient_id, Prescription.status == "PROPOSED")
        )
    )


def check_prescriptions(session, patient_id):
    prescriptions = list(
        session.scalars(
            select(Prescription).where(
                Prescription.patient_id == patient_id, Prescription.status != "WITHDRAWN"
            )
        )
    )
    from ..interfaces.medical import PrescriptionData
    from .medication import validate_prescription

    for prescription in prescriptions:
        revision = session.scalar(
            select(PrescriptionRevision).where(
                PrescriptionRevision.prescription_id == prescription.id,
                PrescriptionRevision.valid_until.is_(None),
            )
        )
        if revision is None:
            raise PreconditionFailed("Falta la revisió d'una prescripció.")
        minutes = tuple(
            session.scalars(
                select(MedicationSchedule.minute_of_day).where(
                    MedicationSchedule.revision_id == revision.id
                )
            )
        )
        validate_prescription(
            PrescriptionData(revision.name, revision.dose, revision.dose_unit, minutes)
        )
    return prescriptions


class MedicalRecordService:
    def __init__(self, sessions, clock):
        self.sessions, self.clock = sessions, clock

    def save_draft(self, actor_id, patient_id, data, *, step=None, continue_step=False):
        """Propietari + DRAFT; desa dades parcials vàlides sense programar visita.

        Continuar exigeix completar el pas actual; desar més tard admet incomplets.
        Qualsevol error reverteix tota l'operació.
        """
        with self.sessions.begin() as session:
            _, record = record_for(session, actor_id, patient_id, owner=True, states={"DRAFT"})
            clean = clean_record(data)
            if continue_step:
                errors = {}
                if step == 1 and not (clean.diseases or clean.no_known_diseases):
                    errors["diseases"] = "Indica les malalties o «Sense malalties conegudes»."
                if step == 2 and not (clean.declared_medication or clean.no_medication):
                    errors["declared_medication"] = "Indica la medicació o «Sense medicació»."
                if step == 3 and (
                    not clean.planned_visit_at or clean.planned_visit_at <= self.clock.now()
                ):
                    errors["planned_visit_at"] = "Tria una data i hora futures."
                if errors:
                    raise InvalidData(errors)
            apply_record(record, clean)

    def submit(self, actor_id, patient_id, *, confirmed=False):
        """DRAFT complet + confirmació → enviament i una visita, mai aprovació.

        Repetir en PENDING_REVIEW és sense canvi després de verificar propietat.
        """
        with self.sessions.begin() as session:
            patient, record = record_for(session, actor_id, patient_id, owner=True)
            if confirmed is not True:
                raise InvalidData({"confirmed": "Confirma que has revisat el resum."})
            if record.status == "PENDING_REVIEW":
                return
            if record.status != "DRAFT":
                raise InvalidTransition()
            clean_record(record_data(record), complete=True)
            now = self.clock.now()
            if not record.planned_visit_at or record.planned_visit_at <= now:
                raise PreconditionFailed("Cal una visita amb data i hora futures abans d'enviar.")
            record.status, record.submitted_at = RecordStatus.PENDING_REVIEW, now
            session.add(
                MedicalVisit(
                    record_id=record.id,
                    doctor_id=patient.doctor_id,
                    scheduled_at=record.planned_visit_at,
                )
            )

    def review(self, actor_id, patient_id, data):
        """Metge assignat; correccions completes i confirmacions sobre dades reals.

        Sense prescripcions cal confirmar explícitament que no cal tractament.
        Una correcció de medicació invalida la confirmació anterior en revisió.
        """
        with self.sessions.begin() as session:
            _, record = record_for(
                session, actor_id, patient_id, doctor=True, states={"PENDING_REVIEW", "VALIDATED"}
            )
            clean = clean_record(data.record, complete=True)
            if clean.planned_visit_at != record.planned_visit_at:
                raise InvalidData(
                    {"planned_visit_at": "Les visites es gestionen a la seva secció."}
                )
            if any(
                type(value) is not bool
                for value in (data.data_reviewed, data.medication_reviewed, data.no_treatment)
            ):
                raise InvalidData({"data_reviewed": "Indica una confirmació vàlida."})
            prescriptions = check_prescriptions(session, patient_id)
            if data.medication_reviewed and bool(prescriptions) == bool(data.no_treatment):
                raise InvalidData(
                    {
                        "no_treatment": "Confirma que no cal tractament "
                        "o prepara les prescripcions corresponents."
                    }
                )
            if record.status == "VALIDATED" and not (
                data.data_reviewed and data.medication_reviewed
            ):
                raise PreconditionFailed("Les dades aprovades han de continuar revisades.")
            medication_changed = (clean.declared_medication, clean.no_medication) != (
                record.declared_medication,
                record.no_medication,
            )
            apply_record(record, clean)
            record.data_reviewed = data.data_reviewed
            record.medication_reviewed = data.medication_reviewed and not (
                medication_changed and record.status != "VALIDATED"
            )

    def request_tests(self, actor_id, patient_id, note):
        """Revisió → proves amb petició no buida; nova petició elimina resultats antics."""
        with self.sessions.begin() as session:
            _, record = record_for(session, actor_id, patient_id, doctor=True)
            note = clean_text(note, "tests_request", required=True)
            if record.status == "PENDING_TESTS" and note == record.tests_request:
                return
            if record.status != "PENDING_REVIEW":
                raise InvalidTransition()
            record.status, record.tests_request, record.tests_results = "PENDING_TESTS", note, None

    def provide_results(self, actor_id, patient_id, results, visit_at=None):
        """Proves pendents; desa text i visita futura opcional sense perdre les anteriors."""
        with self.sessions.begin() as session:
            patient, record = record_for(
                session, actor_id, patient_id, doctor=True, states={"PENDING_TESTS"}
            )
            record.tests_results = clean_text(results, "tests_results", required=True)
            if visit_at is not None:
                clean_record(RecordData(planned_visit_at=visit_at))
                if visit_at <= self.clock.now():
                    raise InvalidData({"visit_at": "La nova visita ha de ser futura."})
                pending = session.scalar(
                    select(MedicalVisit).where(
                        MedicalVisit.record_id == record.id,
                        MedicalVisit.status == "SCHEDULED",
                        MedicalVisit.purpose == "INITIAL",
                    )
                )
                if pending and pending.scheduled_at != visit_at:
                    raise PreconditionFailed(
                        "Completa la visita pendent abans de concertar-ne una altra."
                    )
                if not pending:
                    session.add(
                        MedicalVisit(
                            record_id=record.id, doctor_id=patient.doctor_id, scheduled_at=visit_at
                        )
                    )

    def resume_review(self, actor_id, patient_id):
        """Només reprèn amb resultats nous; reintent coincident en revisió sense canvi."""
        with self.sessions.begin() as session:
            _, record = record_for(session, actor_id, patient_id, doctor=True)
            if record.status == "PENDING_REVIEW" and record.tests_results:
                return
            if record.status != "PENDING_TESTS":
                raise InvalidTransition()
            if not record.tests_results:
                raise PreconditionFailed(
                    "Cal incorporar els resultats abans de reprendre la revisió."
                )
            record.status = "PENDING_REVIEW"

    def complete_visit(self, actor_id, visit_id):
        """Metge assignat; completa simulació immediatament i de manera idempotent."""
        with self.sessions.begin() as session:
            visit = session.get(MedicalVisit, visit_id)
            if visit is None:
                raise NotFound()
            record = session.get(MedicalRecord, visit.record_id)
            record_for(session, actor_id, record.patient_id, doctor=True)
            if visit.purpose != "INITIAL":
                raise InvalidTransition()
            if visit.status == "COMPLETED":
                return
            if record.status not in {"PENDING_REVIEW", "PENDING_TESTS"}:
                raise InvalidTransition()
            visit.status, visit.completed_at = "COMPLETED", self.clock.now()

    def validate(self, actor_id, patient_id):
        """Revisió + dades/medicació/última visita/llindars → aprovació atòmica.

        Activa les propostes amb vigència real, sense activar monitoratge.
        Repetir VALIDATED no altera instants ni crea revisions.
        """
        with self.sessions.begin() as session:
            _, record = record_for(session, actor_id, patient_id, doctor=True)
            if record.status == "VALIDATED":
                return
            if record.status != "PENDING_REVIEW":
                raise InvalidTransition()
            clean_record(record_data(record), complete=True)
            if not record.data_reviewed or not record.medication_reviewed:
                raise PreconditionFailed("Cal confirmar la revisió de dades i medicació.")
            check_prescriptions(session, patient_id)
            latest = session.scalar(
                select(MedicalVisit)
                .where(MedicalVisit.record_id == record.id, MedicalVisit.purpose == "INITIAL")
                .order_by(MedicalVisit.id.desc())
            )
            if not latest or latest.status != "COMPLETED":
                raise PreconditionFailed("Cal completar l'última videoconsulta simulada.")
            sign = session.scalar(select(VitalSign).where(VitalSign.code == "CARDIAC"))
            threshold = (
                session.scalar(
                    select(Threshold).where(
                        Threshold.patient_id == patient_id, Threshold.vital_sign_id == sign.id
                    )
                )
                if sign
                else None
            )
            if not threshold:
                raise PreconditionFailed("Cal configurar els llindars cardíacs i el risc.")
            from ..interfaces.medical import ThresholdData
            from .monitoring import validate_threshold

            validate_threshold(ThresholdData(threshold.minimum, threshold.maximum, threshold.risk))
            if sign.unit != "bpm" or threshold.notify_caregiver or threshold.notify_emergency:
                raise PreconditionFailed(
                    "Cal una política cardíaca mèdica vàlida per a aquesta fase."
                )
            now = self.clock.now()
            for revision in proposed_revisions(session, patient_id):
                revision.valid_from = now
                session.get(Prescription, revision.prescription_id).status = "ACTIVE"
            record.status, record.validated_at, record.validated_by_id = "VALIDATED", now, actor_id
            session.flush()
