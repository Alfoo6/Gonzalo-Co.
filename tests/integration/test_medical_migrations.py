import pytest
from flask_migrate import check, upgrade
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from src.app import create_app
from src.app.extensions import db


@pytest.mark.parametrize("foundation", [False, True])
def test_medical_migration_empty_or_existing_foundation(tmp_path, clock, foundation):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "medical-migration-test",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///" + (tmp_path / "upgrade.sqlite").as_posix(),
        },
        clock=clock,
    )
    with application.app_context():
        if foundation:
            upgrade(revision="ca307be97c99")
            with db.engine.begin() as connection:
                connection.execute(
                    text(
                        "INSERT INTO user (id,email,password_hash,role,name,phone,created_at) "
                        "VALUES (1,'doctor@demo.test','hash-conservat','DOCTOR',"
                        "'Metge editat','123456789',123),"
                        "(2,'patient@demo.test','hash-pacient','PATIENT','Pacient editat',NULL,456)"
                    )
                )
                connection.execute(
                    text("INSERT INTO patient (id,user_id,doctor_id) VALUES (10,2,1)")
                )
                before = connection.execute(text("SELECT * FROM user ORDER BY id")).all()
        upgrade()
        upgrade()
        assert set(inspect(db.engine).get_table_names()) == set(db.metadata.tables) | {
            "alembic_version"
        }
        check()  # No schema drift between migrations and models.
        with db.engine.connect() as connection:
            assert connection.execute(text("PRAGMA foreign_key_check")).all() == []
            assert (
                connection.scalar(text("SELECT unit FROM vital_sign WHERE code='CARDIAC'")) == "bpm"
            )
            assert connection.scalar(text("SELECT count(*) FROM medical_visit")) == 0
            assert connection.scalar(text("SELECT count(*) FROM prescription")) == 0
            assert connection.scalar(text("SELECT count(*) FROM medical_record")) == int(foundation)
            if foundation:
                assert connection.execute(text("SELECT * FROM user ORDER BY id")).all() == before
                assert connection.execute(
                    text("SELECT patient_id,status FROM medical_record")
                ).one() == (10, "DRAFT")
                assert connection.execute(
                    text("SELECT user_id,doctor_id,consent_granted,monitoring_active FROM patient")
                ).one() == (2, 1, 0, 0)
        if foundation:
            with pytest.raises(IntegrityError):
                with db.engine.begin() as connection:
                    connection.execute(text("INSERT INTO medical_record (patient_id) VALUES (10)"))
            with pytest.raises(IntegrityError):
                with db.engine.begin() as connection:
                    connection.execute(text("UPDATE medical_record SET status='VALIDATED'"))
            with pytest.raises(IntegrityError):
                with db.engine.begin() as connection:
                    connection.execute(
                        text(
                            "INSERT INTO threshold (patient_id,vital_sign_id,minimum,maximum,risk) "
                            "VALUES (10,1,100,60,'LOW')"
                        )
                    )
        db.session.remove()
        db.engine.dispose()
