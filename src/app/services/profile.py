import re

from sqlalchemy import select

from ..interfaces.data import ProfileData, ProfileView, user_data
from ..models import Patient, User
from ..models.enums import Role
from ..time_utils import local_date
from .access import AccessPolicy
from .errors import InvalidData


def validate_profile(data, role, today):
    errors = {}
    name = data.name.strip()
    phone = (data.phone or "").strip() or None
    if not name or len(name) > 120:
        errors["name"] = "Escriu el teu nom (màxim 120 caràcters)."
    if role == Role.DOCTOR and not phone:
        errors["phone"] = "El telèfon és obligatori per al metge."
    elif phone and not re.fullmatch(r"\+?[0-9]{9,15}", phone):
        errors["phone"] = "Escriu entre 9 i 15 dígits, amb + opcional al principi."
    if role == Role.DOCTOR and data.birth_date is not None:
        errors["birth_date"] = "La data de naixement només és editable pel pacient."
    elif data.birth_date and data.birth_date > today:
        errors["birth_date"] = "La data de naixement no pot ser futura."
    if errors:
        raise InvalidData(errors)
    return ProfileData(name, phone, data.birth_date)


class ProfileService:
    def __init__(self, sessions, clock):
        self.sessions = sessions
        self.clock = clock

    def get(self, actor_id):
        """Retorna només el perfil propi i el nom del metge, sense ORM lazy."""
        with self.sessions() as session:
            user = AccessPolicy.require_user(session, actor_id)
            doctor_name = None
            if user.role == Role.PATIENT:
                patient = session.scalar(select(Patient).where(Patient.user_id == user.id))
                if patient:
                    doctor_name = session.get(User, patient.doctor_id).name
            return ProfileView(
                user_data(user), ProfileData(user.name, user.phone, user.birth_date), doctor_name
            )

    def update(self, actor_id: int, data: ProfileData) -> ProfileData:
        """Perfil propi vàlid → una transacció; error → cap camp persistent canviat.

        Correu, rol i assignació no formen part del contracte editable.
        """
        with self.sessions.begin() as session:
            user = AccessPolicy.require_user(session, actor_id)
            clean = validate_profile(data, user.role, local_date(self.clock))
            user.name, user.phone = clean.name, clean.phone
            if user.role == Role.PATIENT:
                user.birth_date = clean.birth_date
            session.flush()
        return clean
