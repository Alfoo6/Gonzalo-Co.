"""Comptes ficticis Foundation; no crea ni sobreescriu dades mèdiques."""

from datetime import date

from sqlalchemy import select
from werkzeug.security import generate_password_hash

from src.app import create_app
from src.app.models import Patient, User
from src.app.models.enums import Role

DEMO_PASSWORD = "SeniorLifeDemo!13"
DEMO_ACCOUNTS = (
    ("metge.a@example.test", Role.DOCTOR, "Joan Soler", "+34930000001", None),
    ("metge.b@example.test", Role.DOCTOR, "Laia Roca", "+34930000002", None),
    ("pacient.a@example.test", Role.PATIENT, "Maria Garcia", None, date(1950, 3, 12)),
    ("pacient.b@example.test", Role.PATIENT, "Pere Vidal", None, date(1948, 8, 21)),
)


def seed_demo(sessions, clock):
    """Una transacció idempotent; col·lisió incompatible → rollback total.

    Els perfils, hashes i estats existents no es modifiquen. Només s'afegeixen
    comptes i assignacions absents amb els rols esperats.
    """
    created = 0
    with sessions.begin() as session:
        users = {}
        for email, role, name, phone, birth_date in DEMO_ACCOUNTS:
            user = session.scalar(select(User).where(User.email == email))
            if user and user.role != role:
                raise ValueError(f"Col·lisió incompatible de rol: {email}")
            if not user:
                user = User(
                    email=email,
                    role=role,
                    name=name,
                    phone=phone,
                    birth_date=birth_date,
                    created_at=clock.now(),
                    password_hash=generate_password_hash(DEMO_PASSWORD),
                )
                session.add(user)
                session.flush()
                created += 1
            users[email] = user
        for suffix in ("a", "b"):
            user = users[f"pacient.{suffix}@example.test"]
            doctor = users[f"metge.{suffix}@example.test"]
            patient = session.scalar(select(Patient).where(Patient.user_id == user.id))
            if patient and patient.doctor_id != doctor.id:
                raise ValueError(f"Col·lisió incompatible d'assignació: {user.email}")
            if not patient:
                session.add(Patient(user_id=user.id, doctor_id=doctor.id))
        session.flush()
    return created


if __name__ == "__main__":
    app = create_app()
    services = app.extensions["seniorlife"]
    count = seed_demo(services["sessions"], services["clock"])
    print(f"Demo preparada: {count} comptes nous. Les dades existents es conserven.")
