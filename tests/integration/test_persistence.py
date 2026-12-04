import pytest
from flask_migrate import upgrade
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError

from scripts.seed_demo import seed_demo
from src.app import create_app
from src.app.extensions import db
from src.app.interfaces.data import ProfileData
from src.app.models import Patient, User


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE user SET phone = NULL WHERE role = 'DOCTOR'",
        "UPDATE user SET phone = '  ' WHERE role = 'DOCTOR'",
        "UPDATE user SET name = '  '",
        "UPDATE user SET role = 'ADMIN'",
        "UPDATE user SET email = 'UPPER@example.test'",
        "UPDATE user SET email = 'duplicate@example.test'",
        "UPDATE patient SET doctor_id = 999999",
        "UPDATE patient SET doctor_id = user_id",
        "UPDATE patient SET user_id = (SELECT min(user_id) FROM patient)",
        "UPDATE patient SET monitoring_active = 1, consent_granted = 0",
        "UPDATE patient SET consent_granted = 2",
    ],
)
def test_database_constraints(services, sql):
    """CHECK/FK/UNIQUE són reals, també si s'ometen els serveis."""
    with pytest.raises(IntegrityError):
        with services["sessions"].begin() as session:
            session.execute(text(sql))
    with services["sessions"]() as session:
        assert session.scalar(select(func.count(User.id))) == 4
        assert session.execute(text("PRAGMA foreign_key_check")).all() == []


def test_seed_idempotent_preserves_edits_and_collision_rolls_back(services, ids, clock):
    services["profile"].update(ids["pacient.a"], ProfileData("Nom editat", "123456789"))
    with services["sessions"]() as session:
        before_hash = session.get(User, ids["pacient.a"]).password_hash
    assert seed_demo(services["sessions"], clock) == 0
    assert services["profile"].get(ids["pacient.a"]).data.name == "Nom editat"
    with services["sessions"].begin() as session:
        assert session.get(User, ids["pacient.a"]).password_hash == before_hash
        session.get(Patient, ids["patient.a"]).doctor_id = ids["metge.b"]
    with pytest.raises(ValueError, match="assignació"):
        seed_demo(services["sessions"], clock)
    with services["sessions"]() as session:
        assert session.get(Patient, ids["patient.a"]).doctor_id == ids["metge.b"]
    with services["sessions"].begin() as session:
        user = session.get(User, ids["pacient.b"])
        user.role, user.phone = "DOCTOR", "123456789"
    with pytest.raises(ValueError, match="rol"):
        seed_demo(services["sessions"], clock)


def test_initial_migration_empty_database(tmp_path, clock):
    """Base nova separada de les fixtures create_all i de la demo."""
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "migration-test-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///" + (tmp_path / "migration.sqlite").as_posix(),
        },
        clock=clock,
    )
    with app.app_context():
        upgrade()
        assert set(inspect(db.engine).get_table_names()) == {"user", "patient", "alembic_version"}
        seed_demo(app.extensions["seniorlife"]["sessions"], clock)
        with db.engine.connect() as connection:
            assert connection.scalar(text("PRAGMA foreign_keys")) == 1
            assert connection.execute(text("PRAGMA foreign_key_check")).all() == []
            assert connection.scalar(text("SELECT count(*) FROM user")) == 4
        with pytest.raises(IntegrityError):
            with db.engine.begin() as connection:
                connection.execute(text("UPDATE user SET phone = NULL WHERE role = 'DOCTOR'"))
        with pytest.raises(IntegrityError):
            with db.engine.begin() as connection:
                connection.execute(text("UPDATE patient SET doctor_id = 999999"))
        assert inspect(db.engine).get_check_constraints("user")
        upgrade()  # Reexecutar upgrade conserva la base i els comptes.
        db.session.remove()
        db.engine.dispose()


def test_factory_isolated_and_secret_required(tmp_path, monkeypatch, services, ids, clock):
    monkeypatch.delenv("SENIORLIFE_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="SENIORLIFE_SECRET_KEY"):
        create_app()
    other = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "separate-test-key",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///" + (tmp_path / "other.sqlite").as_posix(),
        },
        clock=clock,
    )
    with other.app_context():
        db.create_all()
        with other.extensions["seniorlife"]["sessions"]() as session:
            assert session.scalar(select(func.count(User.id))) == 0
        assert services["profile"].get(ids["pacient.a"]).account.name == "Maria Garcia"
        db.engine.dispose()
