from datetime import timedelta

import pytest
from flask_migrate import check, upgrade
from sqlalchemy import event, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from scripts.seed_demo import seed_demo
from src.app import create_app
from src.app.extensions import db
from src.app.models import Activity, GroupMembership, InterestGroup
from src.app.services.errors import Forbidden, InvalidData, NotFound
from tests.conftest import csrf_token
from tests.historical_data import seed_phase2, snapshot_columns, snapshot_rows


def all_rows(services):
    with services["sessions"]() as session:
        return {
            table: session.execute(text(f'SELECT * FROM "{table}" ORDER BY id')).all()
            for table in db.metadata.tables
        }


def group_id(services, ids, category="ART"):
    return services["activities"].groups(ids["pacient.a"], ids["patient.a"], category=category)[0][
        "id"
    ]


def post(client, path, **data):
    response = client.get("/profile")
    if response.status_code == 302:
        response = client.get("/login")
    data["csrf_token"] = csrf_token(response)
    return client.post(path, data=data)


def test_search_category_combination_unicode_and_literal_characters(services, ids):
    service = services["activities"]
    actor, patient = ids["pacient.a"], ids["patient.a"]
    assert len(service.groups(actor, patient)) == 7
    assert len(service.groups(actor, patient, query="  MÚSICA  ")) == 1
    assert len(service.groups(actor, patient, query="creativitat", category="ART")) == 1
    assert service.groups(actor, patient, query="creativitat", category="READING") == []
    assert len(service.groups(actor, patient, mine=True)) == 2
    for query in ("inexistent", "%", "_", "' OR 1=1 --", "<script>"):
        assert service.groups(actor, patient, query=query) == []
    for kwargs in ({"category": "inventada"}, {"query": "x" * 121}, {"query": None}):
        with pytest.raises(InvalidData):
            service.groups(actor, patient, **kwargs)


def test_group_detail_actual_participants_and_empty_agenda(services, ids, clock):
    service = services["activities"]
    actor, patient = ids["pacient.a"], ids["patient.a"]
    walking = group_id(services, ids, "WALKING")
    view = service.detail(actor, patient, walking)
    assert view["participants"] == 2 and view["joined"]
    assert len(view["activities"]) == 2
    assert all(
        a["location"] and a["description"] and a["at"] > clock.now() for a in view["activities"]
    )
    with services["sessions"].begin() as session:
        group = InterestGroup(name="Sense agenda", category="ART", description="Grup fictici")
        session.add(group)
        session.flush()
        empty_id = group.id
    view = service.detail(actor, patient, empty_id)
    assert view["participants"] == 0 and not view["joined"] and view["activities"] == []
    with pytest.raises(NotFound):
        service.detail(actor, patient, 999999)


def test_membership_persistence_retries_and_seed_preserves_opt_out(app, services, ids, clock):
    service = services["activities"]
    actor, patient = ids["pacient.a"], ids["patient.a"]
    target = group_id(services, ids)
    service.set_membership(actor, patient, target, joined=True)
    before = all_rows(services)
    clock.value += timedelta(minutes=5)
    service.set_membership(actor, patient, target, joined=True)
    assert all_rows(services) == before
    other = create_app(dict(app.config), clock=clock)
    try:
        assert other.extensions["seniorlife"]["activities"].detail(actor, patient, target)["joined"]
    finally:
        with other.app_context():
            db.session.remove()
            db.engine.dispose()
    walking = group_id(services, ids, "WALKING")
    service.set_membership(actor, patient, walking, joined=False)
    before = all_rows(services)
    clock.value += timedelta(days=30)
    service.set_membership(actor, patient, walking, joined=False)
    seed_demo(services["sessions"], clock)
    seed_demo(services["sessions"], clock)
    assert all_rows(services) == before
    assert not service.detail(actor, patient, walking)["joined"]
    assert service.detail(actor, patient, walking)["participants"] == 1
    service.set_membership(actor, patient, walking, joined=True)
    assert service.detail(actor, patient, walking)["participants"] == 2
    with services["sessions"]() as session:
        memberships = session.scalars(
            select(GroupMembership).where(
                GroupMembership.patient_id == patient, GroupMembership.group_id == walking
            )
        ).all()
        assert len(memberships) == 1 and memberships[0].joined_at == clock.now()


def test_future_agenda_boundaries_order_membership_and_no_writes(services, ids, clock):
    service = services["activities"]
    actor, patient = ids["pacient.a"], ids["patient.a"]
    walking = group_id(services, ids, "WALKING")
    art = group_id(services, ids)
    with services["sessions"].begin() as session:
        for offset, target in ((-1, walking), (0, walking), (2, walking), (1, walking), (1, art)):
            session.add(
                Activity(
                    group_id=target,
                    name=f"Límit {offset}/{target}",
                    description="Trobada fictícia",
                    location="Lloc fictici",
                    starts_at=clock.now() + timedelta(seconds=offset),
                )
            )
    before = all_rows(services)
    upcoming = service.upcoming(actor, patient)
    assert len(upcoming) == 6
    assert [a["at"] for a in upcoming] == sorted(a["at"] for a in upcoming)
    assert upcoming[0]["at"] == clock.now() + timedelta(seconds=1)
    assert all(a["at"] > clock.now() and a["group_id"] != art for a in upcoming)
    service.groups(actor, patient)
    service.detail(actor, patient, walking)
    assert all_rows(services) == before
    service.set_membership(actor, patient, walking, joined=False)
    assert all(a["group_id"] != walking for a in service.upcoming(actor, patient))
    after = all_rows(services)
    assert after["activity"] == before["activity"]
    assert after["interest_group"] == before["interest_group"]


@pytest.mark.parametrize(
    "actor_key,patient_key,error",
    [
        ("pacient.a", "patient.b", NotFound),
        ("metge.a", "patient.a", Forbidden),
        ("metge.b", "patient.a", Forbidden),
        ("pacient.a", "missing", NotFound),
    ],
)
def test_service_authorization_for_every_operation(services, ids, actor_key, patient_key, error):
    service = services["activities"]
    actor, patient = ids[actor_key], ids.get(patient_key, 999999)
    target = group_id(services, ids)
    before = all_rows(services)
    for call in (
        lambda: service.groups(actor, patient),
        lambda: service.detail(actor, patient, target),
        lambda: service.upcoming(actor, patient),
        lambda: service.set_membership(actor, patient, target, joined=True),
        lambda: service.set_membership(actor, patient, target, joined=False),
    ):
        with pytest.raises(error):
            call()
    assert all_rows(services) == before


def test_invalid_membership_and_missing_group_leave_database_intact(services, ids):
    service = services["activities"]
    actor, patient = ids["pacient.a"], ids["patient.a"]
    target = group_id(services, ids)
    before = all_rows(services)
    for joined in ("yes", None, 1):
        with pytest.raises(InvalidData):
            service.set_membership(actor, patient, target, joined=joined)
    for joined in (True, False):
        with pytest.raises(NotFound):
            service.set_membership(actor, patient, 999999, joined=joined)
    service.set_membership(actor, patient, target, joined=False)  # Absent already.
    assert all_rows(services) == before


def test_membership_write_failure_rolls_back(services, ids):
    before = all_rows(services)
    target = group_id(services, ids)

    def fail(session, _context):
        raise RuntimeError("Injected write failure")

    event.listen(Session, "after_flush", fail)
    try:
        with pytest.raises(RuntimeError, match="Injected"):
            services["activities"].set_membership(
                ids["pacient.a"], ids["patient.a"], target, joined=True
            )
    finally:
        event.remove(Session, "after_flush", fail)
    assert all_rows(services) == before


def test_http_discovery_empty_search_cancel_detail_and_xss(client, login, services, ids):
    login()
    page = client.get("/activities?tab=discover&q=creativitat&category=ART")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    group_section = html.split('id="groups-title"')[1].split("</section>")[0]
    assert "Colors compartits" in group_section and "Llegim plegats" not in group_section
    assert "Categories d’interès" in html and "Netejar la cerca" in html
    html = client.get("/activities?tab=discover&q=%3Cscript%3E").get_data(as_text=True)
    assert "No hem trobat cap grup" in html and "&lt;script&gt;" in html
    assert "Prova una altra paraula" in html
    assert client.get("/activities?tab=discover").status_code == 200
    assert client.get("/activities?category=bad").status_code == 422
    assert client.get("/activities?q=" + "x" * 121).status_code == 422
    assert client.get("/activities?tab=bad").status_code == 404
    target = group_id(services, ids)
    with services["sessions"].begin() as session:
        session.get(InterestGroup, target).description = "<script>alert('grup')</script>"
    html = client.get(f"/activities/groups/{target}").get_data(as_text=True)
    assert "&lt;script&gt;" in html and "<script>alert" not in html
    assert "Apuntar-m'hi" in html and "Activitats programades" in html


def test_http_join_leave_confirmation_home_notices_and_patient_isolation(
    client, login, services, ids
):
    login()
    target = group_id(services, ids)
    path = f"/activities/groups/{target}"
    assert "Pintem un paisatge" not in client.get("/").get_data(as_text=True)
    assert "Pintem un paisatge" not in client.get("/notices").get_data(as_text=True)
    before = all_rows(services)
    assert client.post(path + "/join").status_code == 400
    assert post(client, path + "/join", patient_id=ids["patient.b"]).status_code == 403
    assert all_rows(services) == before
    assert post(client, path + "/join").status_code == 303
    after = all_rows(services)
    assert post(client, path + "/join").status_code == 303
    assert all_rows(services) == after
    html = client.get(path).get_data(as_text=True)
    assert "Ja formes part del grup!" in html and "Ja formes part d’aquest grup" in html
    # Home shows the two earliest plans; make the new group's activity the next plan.
    with services["sessions"].begin() as session:
        activity = session.scalar(select(Activity).where(Activity.group_id == target))
        activity.starts_at = services["clock"].now() + timedelta(hours=1)
    home = client.get("/").get_data(as_text=True)
    notices = client.get("/notices").get_data(as_text=True)
    assert "Pintem un paisatge" in home and "Pintem un paisatge" in notices
    assert "Les meves activitats" in notices and "La meva medicació" in notices
    # FixedClock noon UTC + 1h activity offset -> 14:00 Europe/Madrid.
    assert "14:00" in home
    assert post(client, path + "/leave").status_code == 422
    assert services["activities"].detail(ids["pacient.a"], ids["patient.a"], target)["joined"]
    assert client.post(path + "/leave", data={"confirm": "y"}).status_code == 400
    assert post(client, path + "/leave", confirm="y", user_id=ids["pacient.b"]).status_code == 403
    assert post(client, "/logout").status_code == 303
    login("pacient.b")
    assert "Pintem un paisatge" not in client.get("/notices").get_data(as_text=True)
    assert "Apuntar-m'hi" in client.get(path).get_data(as_text=True)
    assert post(client, "/logout").status_code == 303
    login()
    assert post(client, path + "/leave", confirm="y").status_code == 303
    assert "Has sortit del grup" in client.get("/activities").get_data(as_text=True)
    assert "Pintem un paisatge" not in client.get("/").get_data(as_text=True)
    assert "Pintem un paisatge" not in client.get("/notices").get_data(as_text=True)
    assert "Apuntar-m'hi" in client.get(path).get_data(as_text=True)
    for name in ("activity", "interest_group"):
        # The activity date was deliberately edited above; leaving itself preserves it.
        assert len(all_rows(services)[name]) == len(before[name])


def test_empty_personal_groups_agenda_and_group_schedule(client, login, services, ids, clock):
    login()
    service = services["activities"]
    actor, patient = ids["pacient.a"], ids["patient.a"]
    for group in service.groups(actor, patient, mine=True):
        service.set_membership(actor, patient, group["id"], joined=False)
    html = client.get("/activities").get_data(as_text=True)
    assert "Encara no formes part de cap grup" in html
    assert "Encara no tens activitats programades" in html and "Descobrir grups" in html
    assert "No tens recordatoris d’activitats" in client.get("/notices").get_data(as_text=True)
    clock.value += timedelta(days=30)
    target = group_id(services, ids)
    html = client.get(f"/activities/groups/{target}").get_data(as_text=True)
    assert "encara no té activitats futures programades" in html


def test_http_anonymous_and_doctor_denied(client, login, services, ids):
    target = group_id(services, ids)
    path = f"/activities/groups/{target}"
    for route in ("/activities", path):
        assert client.get(route).status_code == 302
    for action in ("join", "leave"):
        assert client.post(path + "/" + action).status_code == 400
        assert post(client, path + "/" + action, confirm="y").status_code == 302
    login("metge.a")
    before = all_rows(services)
    for route in ("/activities", path, "/activities/groups/999999"):
        assert client.get(route).status_code == 403
    for action in ("join", "leave"):
        assert post(client, path + "/" + action, confirm="y").status_code == 403
    assert all_rows(services) == before
    assert "Les meves activitats" not in client.get("/notices").get_data(as_text=True)


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE group_membership SET patient_id=999999",
        "UPDATE group_membership SET group_id=999999",
        "UPDATE group_membership SET left_at=joined_at-1",
        "INSERT INTO group_membership(patient_id,group_id,joined_at) "
        "SELECT patient_id,group_id,joined_at FROM group_membership LIMIT 1",
        "UPDATE interest_group SET category='UNKNOWN'",
        "UPDATE interest_group SET name=' '",
        "UPDATE interest_group SET description=' '",
        "UPDATE activity SET group_id=999999",
        "UPDATE activity SET starts_at=NULL",
        "UPDATE activity SET name=' '",
        "UPDATE activity SET description=' '",
        "UPDATE activity SET location=' '",
        "DELETE FROM interest_group",
    ],
)
def test_social_database_constraints(services, sql):
    before = all_rows(services)
    with pytest.raises(IntegrityError):
        with services["sessions"].begin() as session:
            session.execute(text(sql))
    assert all_rows(services) == before


def test_incremental_social_migration_preserves_all_previous_rows(tmp_path, clock):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "social-migration-test",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///" + (tmp_path / "upgrade.sqlite").as_posix(),
        },
        clock=clock,
    )
    with app.app_context():
        try:
            upgrade(revision="405236cb17e5")
            with db.engine.begin() as connection:
                seed_phase2(connection)
                connection.execute(
                    text(
                        "INSERT INTO iot_device "
                        "(id,patient_id,serial,name,connection_status) "
                        "VALUES (1,1,'OLD','Rellotge conservat','CONNECTED')"
                    )
                )
                connection.execute(
                    text(
                        "INSERT INTO consent_event (patient_id,action,occurred_at) "
                        "VALUES (1,'GRANTED',100)"
                    )
                )
                tables = set(inspect(connection).get_table_names()) - {"alembic_version"}
                columns = snapshot_columns(connection, tables)
                before = snapshot_rows(connection, columns)
            upgrade()
            upgrade()
            check()
            with db.engine.connect() as connection:
                assert snapshot_rows(connection, columns) == before
                assert connection.execute(text("PRAGMA foreign_key_check")).all() == []
                for table in ("interest_group", "group_membership", "activity"):
                    assert connection.scalar(text(f"SELECT count(*) FROM {table}")) == 0
        finally:
            db.session.remove()
            db.engine.dispose()
