import pytest
from werkzeug.security import check_password_hash

from scripts.seed_demo import DEMO_PASSWORD
from src.app.models import User
from tests.conftest import csrf_token


@pytest.mark.parametrize(
    "account,heading", [("pacient.a", "Hola, Maria"), ("metge.a", "Hola, Joan")]
)
def test_login_logout_both_roles(client, login, account, heading):
    """CA-M0-01: accés real, PRG, recursos protegits i sortida POST."""
    assert client.get("/").status_code == 302
    response = login(account)
    assert response.status_code == 303
    home = client.get("/")
    assert heading in home.get_data(as_text=True)
    assert home.headers["Cache-Control"] == "no-store"
    assert client.get("/logout").status_code == 405
    response = client.post("/logout", data={"csrf_token": csrf_token(client.get("/profile"))})
    assert response.status_code == 303
    for path in ("/", "/profile", "/notices"):
        assert client.get(path).status_code == 302


def test_invalid_credentials_generic_and_normalized(client, login):
    unknown = login("unknown", "wrong").get_data(as_text=True)
    wrong = login("pacient.a", "wrong").get_data(as_text=True)
    message = "El correu o la contrasenya no són correctes."
    assert message in unknown and message in wrong
    assert client.get("/").status_code == 302
    assert login("  PACIENT.A").status_code == 303


def test_csrf_all_mutations(client, login):
    assert (
        client.post(
            "/login", data={"email": "pacient.a@example.test", "password": DEMO_PASSWORD}
        ).status_code
        == 400
    )
    login()
    assert client.post("/logout").status_code == 400
    assert client.post("/profile", data={"name": "Intrús"}).status_code == 400
    assert client.post("/profile", data={"csrf_token": "invented"}).status_code == 400
    assert client.get("/").status_code == 200


def test_external_next_is_ignored(client):
    token = csrf_token(client.get("/login?next=https://example.com"))
    response = client.post(
        "/login?next=//example.com",
        data={"email": "pacient.a@example.test", "password": DEMO_PASSWORD, "csrf_token": token},
    )
    assert response.status_code == 303 and response.location == "/"


def test_passwords_hashed_and_no_remember_cookie(client, login, services, ids):
    with services["sessions"]() as session:
        user = session.get(User, ids["pacient.a"])
        assert user.password_hash != DEMO_PASSWORD
        assert check_password_hash(user.password_hash, DEMO_PASSWORD)
    response = login()
    cookies = response.headers.getlist("Set-Cookie")
    assert any("HttpOnly" in value and "SameSite=Lax" in value for value in cookies)
    assert all("remember_token" not in value for value in cookies)
    assert client.get("/login").status_code == 302
