from ..models import Patient, User
from ..models.enums import Role
from .errors import Forbidden, NotFound


class AccessPolicy:
    """Autorització a partir de rols i assignacions persistits, mai del formulari."""

    @staticmethod
    def require_user(session, actor_id):
        actor = session.get(User, actor_id)
        if actor is None:
            raise Forbidden()
        return actor

    @classmethod
    def require_patient_owner(cls, session, actor_id, patient_id):
        actor = cls.require_user(session, actor_id)
        if actor.role != Role.PATIENT:
            raise Forbidden()
        patient = session.get(Patient, patient_id)
        if patient is None or patient.user_id != actor.id:
            raise NotFound()
        return patient

    @classmethod
    def require_assigned_doctor(cls, session, actor_id, patient_id):
        actor = cls.require_user(session, actor_id)
        if actor.role != Role.DOCTOR:
            raise Forbidden()
        patient = session.get(Patient, patient_id)
        if patient is None or patient.doctor_id != actor.id:
            raise NotFound()
        return patient

    @classmethod
    def require_patient_access(cls, session, actor_id, patient_id):
        actor = cls.require_user(session, actor_id)
        if actor.role == Role.DOCTOR:
            return cls.require_assigned_doctor(session, actor_id, patient_id)
        return cls.require_patient_owner(session, actor_id, patient_id)
