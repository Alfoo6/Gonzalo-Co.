import re
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from scripts.seed_demo import DEMO_PASSWORD, seed_demo
from src.app import create_app
from src.app.config import TestingConfig
from src.app.extensions import db
from src.app.models import Patient, User


class FixedClock:
    def __init__(self, value=datetime(2026, 12, 4, 12, 0, tzinfo=UTC)):
        self.value = value

    def now(self):
        return self.value


@pytest.fixture
def clock():
    return FixedClock()


@pytest.fixture
def app(tmp_path, clock):
    config = {key: getattr(TestingConfig, key) for key in dir(TestingConfig) if key.isupper()}
    config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + (tmp_path / "test.sqlite").as_posix()
    application = create_app(config, clock=clock)
    with application.app_context():
        db.create_all()
    services = application.extensions["seniorlife"]
    seed_demo(services["sessions"], clock)
    yield application
    with application.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def services(app):
    return app.extensions["seniorlife"]


@pytest.fixture
def ids(services):
    with services["sessions"]() as session:
        result = {user.email.split("@")[0]: user.id for user in session.scalars(select(User))}
        result.update(
            {
                f"patient.{suffix}": session.scalar(
                    select(Patient.id).where(Patient.user_id == result[f"pacient.{suffix}"])
                )
                for suffix in ("a", "b")
            }
        )
        return result


def csrf_token(response):
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', response.get_data(as_text=True))
    assert match, "No s'ha trobat un token CSRF real"
    return match.group(1)


@pytest.fixture
def login(client):
    def authenticate(account="pacient.a", password=DEMO_PASSWORD):
        token = csrf_token(client.get("/login"))
        return client.post(
            "/login",
            data={"email": f"{account}@example.test", "password": password, "csrf_token": token},
        )

    return authenticate


@pytest.fixture
def profile_post(client):
    def post(**changes):
        token = csrf_token(client.get("/profile"))
        data = {"name": "Nom de prova", "phone": "", "birth_date": "", "csrf_token": token}
        data.update(changes)
        return client.post("/profile", data=data)

    return post
