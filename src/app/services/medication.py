import math
from datetime import date, datetime, time, timedelta

from sqlalchemy import delete, select

from ..models import MedicationIntake, MedicationSchedule, Prescription, PrescriptionRevision
from ..time_utils import MADRID, visit_instant
from .access import AccessPolicy
from .errors import InvalidData, InvalidTransition, NotFound, PreconditionFailed
from .medical_records import clean_text, record_for


def validate_prescription(data):
    errors = {}
    name = clean_text(data.name, "name", required=True, limit=120)
    unit = clean_text(data.dose_unit, "dose_unit", required=True, limit=40)
    if type(data.dose) not in (int, float) or not math.isfinite(data.dose) or data.dose <= 0:
        errors["dose"] = "La dosi ha de ser un nombre finit més gran que zero."
    minutes = data.minutes
    if (
        not isinstance(minutes, (tuple, list))
        or not minutes
        or any(type(m) is not int or not 0 <= m < 1440 for m in minutes)
        or len(set(minutes)) != len(minutes)
    ):
        errors["hours"] = "Indica una o més hores HH:MM diferents."
    if errors:
        raise InvalidData(errors)
    from ..interfaces.medical import PrescriptionData

    return PrescriptionData(name, data.dose, unit, tuple(sorted(minutes)))


class MedicationService:
    def __init__(self, sessions, clock):
        self.sessions, self.clock = sessions, clock

    def create(self, actor_id, patient_id, data):
        """Metge assignat + revisió/aprovat; crea proposta o tractament actiu.

        Valida dosi/horaris al servei. Identitat, revisió i horaris són atòmics.
        No genera preses; no hi ha idempotència de creació per nom.
        """
        with self.sessions.begin() as session:
            _, record = record_for(
                session, actor_id, patient_id, doctor=True, states={"PENDING_REVIEW", "VALIDATED"}
            )
            clean = validate_prescription(data)
            now = self.clock.now()
            active = record.status == "VALIDATED"
            prescription = Prescription(
                patient_id=patient_id, created_at=now, status="ACTIVE" if active else "PROPOSED"
            )
            session.add(prescription)
            session.flush()
            revision = PrescriptionRevision(
                prescription_id=prescription.id,
                revision_number=1,
                name=clean.name,
                dose=clean.dose,
                dose_unit=clean.dose_unit,
                valid_from=now if active else None,
            )
            session.add(revision)
            session.flush()
            session.add_all(
                [
                    MedicationSchedule(revision_id=revision.id, minute_of_day=m)
                    for m in clean.minutes
                ]
            )
            if not active:
                record.medication_reviewed = False
            result = prescription.id
        return result

    def update_proposal(self, actor_id, prescription_id, data):
        """Contracte de fase 2: només propostes encara no efectives."""
        self._update(actor_id, prescription_id, data, proposal_only=True)

    def update(self, actor_id, prescription_id, data):
        """Metge assignat; edita proposta o crea revisió amb efecte estrictament futur.

        Mateix contingut normalitzat: cap revisió nova. Una revisió efectiva només
        es tanca; nom, dosi i horaris antics es conserven, també sense preses desades.
        """
        self._update(actor_id, prescription_id, data)

    def _update(self, actor_id, prescription_id, data, *, proposal_only=False):
        with self.sessions.begin() as session:
            prescription = session.get(Prescription, prescription_id)
            if prescription is None:
                raise NotFound()
            _, record = record_for(
                session,
                actor_id,
                prescription.patient_id,
                doctor=True,
                states={"PENDING_REVIEW", "VALIDATED"},
            )
            proposed = prescription.status == "PROPOSED"
            if prescription.status == "WITHDRAWN" or (proposal_only and not proposed):
                raise InvalidTransition()
            clean = validate_prescription(data)
            revision = session.scalar(
                select(PrescriptionRevision).where(
                    PrescriptionRevision.prescription_id == prescription.id,
                    PrescriptionRevision.valid_until.is_(None),
                )
            )
            minutes = tuple(
                session.scalars(
                    select(MedicationSchedule.minute_of_day)
                    .where(MedicationSchedule.revision_id == revision.id)
                    .order_by(MedicationSchedule.minute_of_day)
                )
            )
            if (revision.name, revision.dose, revision.dose_unit, minutes) == (
                clean.name,
                clean.dose,
                clean.dose_unit,
                clean.minutes,
            ):
                return
            if not proposed:
                now = self.clock.now()
                revision.valid_until = now
                session.flush()  # Close before opening: the partial unique index remains valid.
                revision = PrescriptionRevision(
                    prescription_id=prescription.id,
                    revision_number=revision.revision_number + 1,
                    valid_from=now,
                    name=clean.name,
                    dose=clean.dose,
                    dose_unit=clean.dose_unit,
                )
                session.add(revision)
                session.flush()
            else:
                session.execute(
                    delete(MedicationSchedule).where(MedicationSchedule.revision_id == revision.id)
                )
            revision.name, revision.dose, revision.dose_unit = (
                clean.name,
                clean.dose,
                clean.dose_unit,
            )
            session.add_all(
                [
                    MedicationSchedule(revision_id=revision.id, minute_of_day=m)
                    for m in clean.minutes
                ]
            )
            if proposed:
                record.medication_reviewed = False

    def withdraw_proposal(self, actor_id, prescription_id):
        """Descarta proposta; reintent sense canviar l'instant. No reactiva retirades."""
        self._withdraw(actor_id, prescription_id, proposal_only=True)

    def withdraw(self, actor_id, prescription_id):
        """Metge assignat; retira només les preses futures, preservant tot el passat.

        Repetir conserva withdrawn_at; mai reactiva ni esborra revisions o resultats.
        """
        self._withdraw(actor_id, prescription_id)

    def _withdraw(self, actor_id, prescription_id, *, proposal_only=False):
        with self.sessions.begin() as session:
            prescription = session.get(Prescription, prescription_id)
            if prescription is None:
                raise NotFound()
            _, record = record_for(
                session,
                actor_id,
                prescription.patient_id,
                doctor=True,
                states={"PENDING_REVIEW", "VALIDATED"},
            )
            if prescription.status == "WITHDRAWN":
                return
            if proposal_only and prescription.status != "PROPOSED":
                raise InvalidTransition()
            now = self.clock.now()
            if prescription.status == "ACTIVE":
                revision = session.scalar(
                    select(PrescriptionRevision).where(
                        PrescriptionRevision.prescription_id == prescription.id,
                        PrescriptionRevision.valid_until.is_(None),
                    )
                )
                revision.valid_until = now
            else:
                record.medication_reviewed = False
            prescription.status, prescription.withdrawn_at = "WITHDRAWN", now

    def occurrences(self, actor_id, patient_id, start, end):
        """Lectura autoritzada de [start,end] UTC, incloses revisions retirades.

        Reconstrueix NOT_RECORDED sense inserir files; ús intern/tests d'historial,
        sense pantalla de consulta de dies anteriors.
        """
        with self.sessions() as session:
            AccessPolicy.require_patient_access(session, actor_id, patient_id)
            return self._occurrences(session, patient_id, start, end)

    @staticmethod
    def _occurrences(session, patient_id, start, end):
        results = {
            (i.prescription_id, i.scheduled_date, i.scheduled_minute): i
            for i in session.scalars(
                select(MedicationIntake)
                .join(Prescription, Prescription.id == MedicationIntake.prescription_id)
                .where(
                    Prescription.patient_id == patient_id,
                    MedicationIntake.scheduled_at >= start,
                    MedicationIntake.scheduled_at <= end,
                )
            )
        }
        revisions = session.execute(
            select(PrescriptionRevision, MedicationSchedule)
            .join(Prescription, Prescription.id == PrescriptionRevision.prescription_id)
            .join(MedicationSchedule, MedicationSchedule.revision_id == PrescriptionRevision.id)
            .where(
                Prescription.patient_id == patient_id,
                PrescriptionRevision.valid_from.is_not(None),
                PrescriptionRevision.valid_from < end,
                (PrescriptionRevision.valid_until.is_(None))
                | (PrescriptionRevision.valid_until >= start),
            )
        ).all()
        items = []
        day = start.astimezone(MADRID).date()
        while day <= end.astimezone(MADRID).date():
            for revision, schedule in revisions:
                minute = schedule.minute_of_day
                try:
                    at = visit_instant(datetime.combine(day, time(minute // 60, minute % 60)))
                except ValueError:  # Nonexistent local hour: omit; ambiguous: fold=0 once.
                    continue
                if not (
                    start <= at <= end
                    and revision.valid_from < at
                    and (revision.valid_until is None or at <= revision.valid_until)
                ):
                    continue
                result = results.get((revision.prescription_id, day, minute))
                items.append(
                    dict(
                        prescription_id=revision.prescription_id,
                        revision_id=revision.id,
                        day=day,
                        minute=minute,
                        at=at,
                        hour=f"{minute // 60:02d}:{minute % 60:02d}",
                        name=revision.name,
                        dose=revision.dose,
                        dose_unit=revision.dose_unit,
                        status=result.status if result else "NOT_RECORDED",
                        taken_at=result.taken_at if result else None,
                    )
                )
            day += timedelta(days=1)
        return sorted(items, key=lambda i: (i["at"], i["prescription_id"]))

    def daily_view(self, actor_id, patient_id):
        """Només propietari: avui, progrés, tractament i pròximes 24 h; GET no escriu."""
        with self.sessions() as session:
            AccessPolicy.require_patient_owner(session, actor_id, patient_id)
            now = self.clock.now()
            today = now.astimezone(MADRID).date()
            start = visit_instant(datetime.combine(today, time.min))
            end = visit_instant(datetime.combine(today + timedelta(days=1), time.min))
            items = self._occurrences(session, patient_id, start, end - timedelta(microseconds=1))
            for item in items:
                item["due"] = item["at"] <= now
            upcoming = [
                i
                for i in self._occurrences(session, patient_id, now, now + timedelta(hours=24))
                if i["at"] > now and i["status"] == "NOT_RECORDED"
            ]
            return dict(
                today=today,
                items=items,
                upcoming=upcoming,
                total=len(items),
                taken=sum(i["status"] == "TAKEN" for i in items),
                pending=sum(i["due"] and i["status"] != "TAKEN" for i in items),
            )

    def set_intake(self, actor_id, prescription_id, day, minute, taken):
        """Propietari + ocurrència vençuda d'avui; fixa un resultat únic atòmicament.

        Repetir TAKEN conserva taken_at. Desmarcar conserva la fila i esborra
        només taken_at; cap modificació de pauta o de revisió històrica.
        """
        with self.sessions.begin() as session:
            prescription = session.get(Prescription, prescription_id)
            if prescription is None:
                raise NotFound()
            AccessPolicy.require_patient_owner(session, actor_id, prescription.patient_id)
            now = self.clock.now()
            if (
                type(day) is not date
                or type(minute) is not int
                or not 0 <= minute < 1440
                or type(taken) is not bool
            ):
                raise InvalidData({"intake": "Revisa la presa que vols registrar."})
            if day != now.astimezone(MADRID).date():
                raise PreconditionFailed("Només pots registrar les preses d'avui.")
            try:
                at = visit_instant(datetime.combine(day, time(minute // 60, minute % 60)))
            except ValueError:
                raise PreconditionFailed("Aquesta hora no té cap presa programada.") from None
            if at > now:
                raise PreconditionFailed("Espera que arribi l'hora de la presa.")
            items = self._occurrences(session, prescription.patient_id, at, at)
            occurrence = next((i for i in items if i["prescription_id"] == prescription_id), None)
            if occurrence is None:
                raise NotFound()
            intake = session.scalar(
                select(MedicationIntake).where(
                    MedicationIntake.prescription_id == prescription_id,
                    MedicationIntake.scheduled_date == day,
                    MedicationIntake.scheduled_minute == minute,
                )
            )
            if intake is None:
                intake = MedicationIntake(
                    prescription_id=prescription_id,
                    revision_id=occurrence["revision_id"],
                    scheduled_date=day,
                    scheduled_minute=minute,
                    scheduled_at=at,
                    status="NOT_RECORDED",
                )
                session.add(intake)
            if taken and intake.status != "TAKEN":
                intake.status, intake.taken_at = "TAKEN", now
            elif not taken:
                intake.status, intake.taken_at = "NOT_RECORDED", None
