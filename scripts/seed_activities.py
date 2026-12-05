"""Fictional group catalogue; existing groups, activities and choices never change."""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from src.app.models import Activity, GroupMembership, InterestGroup, Patient, User
from src.app.models.activities import InterestCategory

DEMO_GROUPS = (
    (
        "Passejades amb calma",
        InterestCategory.WALKING,
        "Caminades tranquil·les i conversa, cadascú al seu ritme.",
        "Un tomb entre arbres",
        "Compartim una passejada suau i una estona de conversa.",
        "Entrada del Parc de la Brisa (fictici)",
    ),
    (
        "Llegim plegats",
        InterestCategory.READING,
        "Històries curtes, llibres i converses per compartir el gust per la lectura.",
        "Una tarda de relats",
        "Porta un relat que t’agradi o vine a escoltar.",
        "Biblioteca dels Somriures, sala 1 (fictícia)",
    ),
    (
        "Ens movem suaument",
        InterestCategory.EXERCISE,
        "Moviment suau i estiraments en bona companyia, sense presses.",
        "Moviment i benestar",
        "Una estona de moviments senzills adaptats al teu ritme.",
        "Centre Cívic l’Alzina, sala verda (fictici)",
    ),
    (
        "Colors compartits",
        InterestCategory.ART,
        "Pintura i creativitat per experimentar amb colors. No cal experiència.",
        "Pintem un paisatge",
        "Explorem els colors amb un paisatge imaginari.",
        "Taller dels Colors, aula 2 (fictici)",
    ),
    (
        "Una partida i un somriure",
        InterestCategory.GAMES,
        "Dòmino, cartes i jocs de taula per passar una bona estona.",
        "Tarda de dòmino",
        "Compartim taula i aprenem les regles plegats.",
        "Casal de la Plaça Serena (fictici)",
    ),
    (
        "Música i records",
        InterestCategory.MUSIC,
        "Cançons, ritmes i records per escoltar i cantar plegats.",
        "Cançons que ens acompanyen",
        "Escoltem melodies i compartim els records que ens porten.",
        "Espai Musical la Melodia (fictici)",
    ),
    (
        "El petit jardí",
        InterestCategory.GARDENING,
        "Plantes i jardineria per aprendre i cuidar petits racons verds.",
        "Plantem aromàtiques",
        "Descobrim les olors de les plantes i preparem un petit test.",
        "Hort del Roure, taula de cultiu (fictici)",
    ),
)


def seed_activities(session, clock):
    """Use the caller's transaction. Create samples only with a new catalogue group.

    Never roll dates forward or repopulate an existing group's agenda. Default
    memberships are added once; left_at tombstones preserve subsequent opt-outs.
    """
    now = clock.now()
    local_day = now.astimezone(ZoneInfo("Europe/Madrid")).date()
    groups = []
    for index, (name, category, description, title, activity_description, location) in enumerate(
        DEMO_GROUPS
    ):
        group = session.scalar(select(InterestGroup).where(InterestGroup.name == name))
        if group is None:
            group = InterestGroup(name=name, category=category, description=description)
            session.add(group)
            session.flush()
            for offset in (index + 2, index + 9):
                session.add(
                    Activity(
                        group_id=group.id,
                        name=title,
                        description=activity_description,
                        starts_at=datetime.combine(
                            local_day + timedelta(days=offset),
                            time(10 if index % 2 == 0 else 17),
                            tzinfo=ZoneInfo("Europe/Madrid"),
                        ),
                        location=location,
                    )
                )
        groups.append(group)
    for suffix, indexes in (("a", (0, 1)), ("b", (0, 5))):
        patient_id = session.scalar(
            select(Patient.id)
            .join(User, User.id == Patient.user_id)
            .where(User.email == f"pacient.{suffix}@example.test")
        )
        if patient_id is None:
            continue
        for index in indexes:
            group = groups[index]
            existing = session.scalar(
                select(GroupMembership.id).where(
                    GroupMembership.patient_id == patient_id,
                    GroupMembership.group_id == group.id,
                )
            )
            if existing is None:
                session.add(
                    GroupMembership(
                        patient_id=patient_id,
                        group_id=group.id,
                        joined_at=now,
                    )
                )
