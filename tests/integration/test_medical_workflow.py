"""CA-M1-01–05, CA-M4-01 i permisos M0 sobre SQLite real i CSRF real."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event, func, select, text
from sqlalchemy.exc import IntegrityError

from src.app import create_app
from src.app.extensions import db
from src.app.interfaces.medical import PrescriptionData, RecordData, ReviewData, ThresholdData
from src.app.models import (
    MedicalRecord,
    MedicalVisit,
    Patient,
    Prescription,
    PrescriptionRevision,
    Threshold,
)
from src.app.services.errors import (
    Forbidden,
    InvalidData,
    InvalidTransition,
    NotFound,
    PreconditionFailed,
)
from tests.conftest import csrf_token


def data(clock):
    return RecordData(
        no_known_diseases=True, no_medication=True, planned_visit_at=clock.now() + timedelta(days=2)
    )


def pending(services, ids, clock):
    service = services["records"]
    service.save_draft(ids["pacient.a"], ids["patient.a"], data(clock))
    service.submit(ids["pacient.a"], ids["patient.a"], confirmed=True)
    return services["queries"].patient_view(ids["metge.a"], ids["patient.a"])


def ready(services, ids, clock, *, prescription=False):
    view = pending(services, ids, clock)
    if prescription:
        services["medication"].create(
            ids["metge.a"],
            ids["patient.a"],
            PrescriptionData("Medicament fictici A", 2.5, "unitats fictícies", (480, 1200)),
        )
    services["records"].review(
        ids["metge.a"], ids["patient.a"], ReviewData(data(clock), True, True, not prescription)
    )
    services["records"].complete_visit(ids["metge.a"], view["visits"][0]["id"])
    services["monitoring"].configure_threshold(
        ids["metge.a"], ids["patient.a"], view["sign_id"], ThresholdData(55, 110, "MEDIUM")
    )
    return view


def snapshot(services, ids):
    return services["queries"].patient_view(ids["metge.a"], ids["patient.a"])


def post(client, path, values=None, *, source=None):
    token = csrf_token(client.get(source or path))
    return client.post(path, data={"csrf_token": token, **(values or {})})


def test_four_steps_partial_save_new_session_and_submission(
    app, client, login, services, ids, clock
):
    login()
    assert client.get("/medical-record/steps/0").status_code == 404
    assert post(client, "/medical-record/steps/1", {"intent": "continue"}).status_code == 422
    assert (
        post(
            client, "/medical-record/steps/1", {"symptoms": "Cansament fictici", "intent": "save"}
        ).status_code
        == 303
    )
    # A new application and browser session recover the persisted draft.
    other = create_app(dict(app.config), clock=clock)
    other_client = other.test_client()
    token = csrf_token(other_client.get("/login"))
    from scripts.seed_demo import DEMO_PASSWORD

    other_client.post(
        "/login",
        data={"email": "pacient.a@example.test", "password": DEMO_PASSWORD, "csrf_token": token},
    )
    assert "Cansament fictici" in other_client.get("/medical-record/steps/1").get_data(as_text=True)
    with other.app_context():
        db.engine.dispose()
    assert (
        post(
            client,
            "/medical-record/steps/1",
            {"no_known_diseases": "y", "symptoms": "Cansament fictici", "intent": "continue"},
        ).status_code
        == 303
    )
    assert post(client, "/medical-record/steps/2", {"intent": "continue"}).status_code == 422
    assert (
        post(
            client, "/medical-record/steps/2", {"no_medication": "y", "intent": "continue"}
        ).status_code
        == 303
    )
    assert (
        post(
            client, "/medical-record/steps/3", {"planned_visit_at": "wrong", "intent": "save"}
        ).status_code
        == 422
    )
    assert (
        post(
            client,
            "/medical-record/steps/3",
            {"planned_visit_at": "2026-12-03T10:00", "intent": "continue"},
        ).status_code
        == 422
    )
    assert (
        post(
            client,
            "/medical-record/steps/3",
            {"planned_visit_at": "2026-12-06T15:00", "intent": "continue"},
        ).status_code
        == 303
    )
    summary = client.get("/medical-record/steps/4").get_data(as_text=True)
    assert 'aria-current="step"' in summary and "Sense malalties conegudes" in summary
    assert "Cansament fictici" in summary and "06/12/2026" in summary
    assert "+0100" in summary and "Enviar al metge" in summary
    assert snapshot(services, ids)["record"]["status"] == "DRAFT"
    assert (
        post(client, "/medical-record/submit", source="/medical-record/steps/4").status_code == 422
    )
    assert (
        post(
            client, "/medical-record/submit", {"confirmed": "y"}, source="/medical-record/steps/4"
        ).status_code
        == 303
    )
    assert (
        post(client, "/medical-record/submit", {"confirmed": "y"}, source="/profile").status_code
        == 303
    )
    assert len(snapshot(services, ids)["visits"]) == 1
    assert client.get("/medical-record/steps/1").status_code == 303
    assert (
        post(
            client, "/medical-record/steps/1", {"diseases": "Canvi prohibit"}, source="/profile"
        ).status_code
        == 409
    )
    assert snapshot(services, ids)["record"]["diseases"] is None
    assert not snapshot(services, ids)["monitoring_active"]


@pytest.mark.parametrize(
    "change",
    [
        {"no_known_diseases": False},
        {"no_medication": False},
        {"diseases": "conflicte"},
        {"declared_medication": "conflicte"},
        {"planned_visit_at": None},
        {"planned_visit_at": datetime(2026, 12, 1, tzinfo=UTC)},
    ],
)
def test_incomplete_or_conflicting_submission_changes_nothing(services, ids, clock, change):
    invalid = replace(data(clock), **change)
    # Conflicting present fields fail even as a partial draft.
    try:
        services["records"].save_draft(ids["pacient.a"], ids["patient.a"], invalid)
    except InvalidData:
        pass
    with pytest.raises((InvalidData, PreconditionFailed)):
        services["records"].submit(ids["pacient.a"], ids["patient.a"], confirmed=True)
    view = snapshot(services, ids)
    assert view["record"]["status"] == "DRAFT" and view["visits"] == []


@pytest.mark.parametrize("missing", ["data", "medication", "visit", "threshold", "declaration"])
def test_each_validation_prerequisite_is_required(services, ids, clock, missing):
    ready(services, ids, clock, prescription=True)
    with services["sessions"].begin() as session:
        record = session.scalar(
            select(MedicalRecord).where(MedicalRecord.patient_id == ids["patient.a"])
        )
        if missing == "data":
            record.data_reviewed = False
        elif missing == "medication":
            record.medication_reviewed = False
        elif missing == "visit":
            visit = session.scalar(select(MedicalVisit).where(MedicalVisit.record_id == record.id))
            visit.status, visit.completed_at = "SCHEDULED", None
        elif missing == "threshold":
            session.delete(
                session.scalar(select(Threshold).where(Threshold.patient_id == ids["patient.a"]))
            )
        else:
            record.no_known_diseases = False
    before = snapshot(services, ids)
    with pytest.raises((InvalidData, PreconditionFailed)):
        services["records"].validate(ids["metge.a"], ids["patient.a"])
    assert snapshot(services, ids) == before
    with services["sessions"]() as session:
        assert (
            session.scalar(
                select(Prescription.status).where(Prescription.patient_id == ids["patient.a"])
            )
            == "PROPOSED"
        )


@pytest.mark.parametrize("with_prescription", [True, False])
def test_validation_atomic_activation_retry_and_patient_readonly(
    services, ids, clock, client, login, with_prescription
):
    ready(services, ids, clock, prescription=with_prescription)
    services["records"].validate(ids["metge.a"], ids["patient.a"])
    before = snapshot(services, ids)
    clock.value += timedelta(hours=1)
    services["records"].validate(ids["metge.a"], ids["patient.a"])
    assert snapshot(services, ids) == before
    assert before["record"]["status"] == "VALIDATED" and not before["monitoring_active"]
    with services["sessions"]() as session:
        patient = session.get(Patient, ids["patient.a"])
        assert not patient.consent_granted
        revisions = list(
            session.scalars(
                select(PrescriptionRevision)
                .join(Prescription)
                .where(Prescription.patient_id == patient.id)
            )
        )
        assert len(revisions) == int(with_prescription)
        if with_prescription:
            assert revisions[0].valid_from == before["record"]["validated_at"]
            assert len(before["prescriptions"]) == 1
            assert before["prescriptions"][0]["status"] == "ACTIVE"
    login()
    html = client.get("/health").get_data(as_text=True)
    assert "Validat pel metge" in html and "El seguiment està aturat" in html
    assert ("Medicament fictici A" in html) == with_prescription
    assert (
        post(client, "/medical-record/submit", {"confirmed": "y"}, source="/profile").status_code
        == 409
    )


def test_tests_flow_new_request_clears_old_results_and_preserves_visits(services, ids, clock):
    view = pending(services, ids, clock)
    original_data = data(clock)
    s, doctor, patient = services["records"], ids["metge.a"], ids["patient.a"]
    with pytest.raises(InvalidData):
        s.request_tests(doctor, patient, "  ")
    s.complete_visit(doctor, view["visits"][0]["id"])
    completed = snapshot(services, ids)["visits"][0]["completed_at"]
    clock.value += timedelta(minutes=1)
    s.complete_visit(doctor, view["visits"][0]["id"])
    assert snapshot(services, ids)["visits"][0]["completed_at"] == completed
    s.request_tests(doctor, patient, "Informació addicional fictícia")
    with pytest.raises(PreconditionFailed):
        s.resume_review(doctor, patient)
    with pytest.raises(InvalidTransition):
        s.validate(doctor, patient)
    with pytest.raises(InvalidTransition):
        s.review(doctor, patient, ReviewData(data(clock), True, True, True))
    new_at = clock.now() + timedelta(days=3)
    s.provide_results(doctor, patient, "Resultats ficticis", new_at)
    s.provide_results(doctor, patient, "Resultats ficticis", new_at)
    s.request_tests(doctor, patient, "Informació addicional fictícia")
    assert snapshot(services, ids)["record"]["tests_results"] == "Resultats ficticis"
    assert len(snapshot(services, ids)["visits"]) == 2
    with pytest.raises(PreconditionFailed):
        s.provide_results(doctor, patient, "Canvi que s'ha de revertir", new_at + timedelta(days=1))
    assert snapshot(services, ids)["record"]["tests_results"] == "Resultats ficticis"
    s.resume_review(doctor, patient)
    s.resume_review(doctor, patient)
    with pytest.raises(InvalidTransition):
        s.provide_results(doctor, patient, "Fora d'estat")
    s.review(doctor, patient, ReviewData(original_data, True, True, True))
    services["monitoring"].configure_threshold(
        doctor, patient, view["sign_id"], ThresholdData(60, 100, "LOW")
    )
    with pytest.raises(PreconditionFailed, match="última"):
        s.validate(doctor, patient)
    s.complete_visit(doctor, snapshot(services, ids)["visits"][0]["id"])
    s.request_tests(doctor, patient, "Segona petició")
    assert snapshot(services, ids)["record"]["tests_results"] is None
    s.provide_results(doctor, patient, "Nous resultats")
    s.resume_review(doctor, patient)
    s.validate(doctor, patient)


def test_approval_rollback_after_flush(services, ids, clock):
    ready(services, ids, clock, prescription=True)
    before = snapshot(services, ids)

    def fail(_session, _context):
        raise RuntimeError("Injected after SQL writes")

    event.listen(services["sessions"], "after_flush", fail)
    try:
        with pytest.raises(RuntimeError, match="Injected"):
            services["records"].validate(ids["metge.a"], ids["patient.a"])
    finally:
        event.remove(services["sessions"], "after_flush", fail)
    assert snapshot(services, ids) == before
    with services["sessions"]() as session:
        revision = session.scalar(
            select(PrescriptionRevision)
            .join(Prescription)
            .where(Prescription.patient_id == ids["patient.a"])
        )
        assert revision.valid_from is None


def test_proposals_corrections_withdrawal_and_explicit_no_treatment(services, ids, clock):
    view = pending(services, ids, clock)
    s, d, p = services["records"], ids["metge.a"], ids["patient.a"]
    with pytest.raises(InvalidData):
        s.review(d, p, ReviewData(data(clock), True, True, False))
    s.review(d, p, ReviewData(data(clock), True, True, True))
    prescription = services["medication"].create(d, p, PrescriptionData("Fictici", 1, "u", (480,)))
    assert not snapshot(services, ids)["record"]["medication_reviewed"]
    s.review(d, p, ReviewData(data(clock), True, True, False))
    services["medication"].update_proposal(
        d, prescription, PrescriptionData("Corregit", 2, "u", (480, 1200))
    )
    assert not snapshot(services, ids)["record"]["medication_reviewed"]
    assert snapshot(services, ids)["prescriptions"][0]["hours"] == "08:00, 20:00"
    changed = replace(data(clock), no_medication=False, declared_medication="Declaració corregida")
    s.review(d, p, ReviewData(changed, True, True, False))
    assert not snapshot(services, ids)["record"]["medication_reviewed"]
    s.review(d, p, ReviewData(changed, True, True, False))
    services["medication"].withdraw_proposal(d, prescription)
    services["medication"].withdraw_proposal(d, prescription)
    with pytest.raises(InvalidTransition):
        services["medication"].update_proposal(
            d, prescription, PrescriptionData("No", 1, "u", (480,))
        )
    assert snapshot(services, ids)["prescriptions"] == []
    with pytest.raises(InvalidData):
        s.review(d, p, ReviewData(changed, True, True, False))
    s.review(d, p, ReviewData(changed, True, True, True))
    s.complete_visit(d, view["visits"][0]["id"])
    services["monitoring"].configure_threshold(d, p, view["sign_id"], ThresholdData(60, 100, "LOW"))
    s.validate(d, p)
    with services["sessions"]() as session:
        assert session.get(Prescription, prescription).status == "WITHDRAWN"


@pytest.mark.parametrize(
    "actor,error", [("metge.b", NotFound), ("pacient.a", Forbidden), ("pacient.b", Forbidden)]
)
def test_all_doctor_commands_check_assignment(services, ids, clock, actor, error):
    view = pending(services, ids, clock)
    prescription = services["medication"].create(
        ids["metge.a"], ids["patient.a"], PrescriptionData("Fictici", 1, "u", (480,))
    )
    before = snapshot(services, ids)
    a, p, s = ids[actor], ids["patient.a"], services["records"]
    commands = [
        lambda: s.review(a, p, ReviewData(data(clock), True, True, False)),
        lambda: s.request_tests(a, p, "Motiu"),
        lambda: s.provide_results(a, p, "Resultats"),
        lambda: s.resume_review(a, p),
        lambda: s.validate(a, p),
        lambda: s.complete_visit(a, view["visits"][0]["id"]),
        lambda: services["medication"].create(a, p, PrescriptionData("F", 1, "u", (480,))),
        lambda: services["medication"].update_proposal(
            a, prescription, PrescriptionData("F", 2, "u", (600,))
        ),
        lambda: services["medication"].withdraw_proposal(a, prescription),
        lambda: services["monitoring"].configure_threshold(
            a, p, view["sign_id"], ThresholdData(60, 100, "LOW")
        ),
    ]
    for command in commands:
        with pytest.raises(error):
            command()
        assert snapshot(services, ids) == before


def test_own_record_permissions_and_invalid_transitions(services, ids, clock):
    s, p, d = services["records"], ids["patient.a"], ids["metge.a"]
    for operation in (
        lambda: s.validate(d, p),
        lambda: s.request_tests(d, p, "Proves"),
        lambda: s.resume_review(d, p),
        lambda: s.provide_results(d, p, "R"),
        lambda: s.review(d, p, ReviewData(data(clock))),
    ):
        with pytest.raises(InvalidTransition):
            operation()
    with pytest.raises(NotFound):
        s.save_draft(ids["pacient.b"], p, data(clock))
    with pytest.raises(Forbidden):
        s.submit(d, p, confirmed=True)
    pending(services, ids, clock)
    with pytest.raises(InvalidTransition):
        s.save_draft(ids["pacient.a"], p, data(clock))
    s.request_tests(d, p, "Proves")
    with pytest.raises(InvalidTransition):
        s.submit(ids["pacient.a"], p, confirmed=True)


def test_doctor_dashboard_http_actions_errors_and_cross_access(client, login, services, ids, clock):
    view = pending(services, ids, clock)
    login("metge.a")
    base = f"/medical/patients/{ids['patient.a']}"
    assert client.get("/medical").status_code == 200
    html = client.get("/medical").get_data(as_text=True)
    assert "Maria Garcia" in html and "Pere Vidal" not in html
    assert services["queries"].dashboard(ids["metge.a"])["pending"] == 1
    assert client.get(base).status_code == 200
    assert post(client, base + "/record/validate", source=base).status_code == 409
    assert (
        post(
            client,
            base + "/prescriptions",
            {"name": "Medicament fictici", "dose": "2", "dose_unit": "u", "hours": "25:30"},
            source=base,
        ).status_code
        == 422
    )
    assert (
        post(
            client,
            base + "/prescriptions",
            {"name": "Medicament fictici", "dose": "2", "dose_unit": "u", "hours": "08:00, 20:00"},
            source=base,
        ).status_code
        == 303
    )
    assert (
        post(
            client,
            base + "/record/review",
            {
                "no_known_diseases": "y",
                "no_medication": "y",
                "data_reviewed": "y",
                "medication_reviewed": "y",
            },
            source=base,
        ).status_code
        == 303
    )
    assert (
        post(
            client,
            base + "/thresholds",
            {"minimum": "100", "maximum": "60", "risk": "LOW"},
            source=base,
        ).status_code
        == 422
    )
    assert (
        post(
            client,
            base + "/thresholds",
            {"minimum": "60", "maximum": "100", "risk": "LOW"},
            source=base,
        ).status_code
        == 303
    )
    assert (
        post(client, base + f"/visits/{view['visits'][0]['id']}/complete", source=base).status_code
        == 303
    )
    assert post(client, base + "/record/validate", source=base).status_code == 303
    assert services["queries"].dashboard(ids["metge.a"])["pending"] == 0
    assert post(client, base + "/record/validate", source=base).status_code == 303
    assert (
        client.post(base + "/record/tests", data={"tests_request": "sense CSRF"}).status_code == 400
    )
    foreign = f"/medical/patients/{ids['patient.b']}"
    assert (
        client.get(foreign).status_code == client.get("/medical/patients/999999").status_code == 404
    )
    assert post(client, foreign + "/record/validate", source=base).status_code == 404
    post(client, "/logout", source="/profile")
    login("pacient.a")
    assert client.get(base).status_code == 403
    assert post(client, base + "/record/validate", source="/profile").status_code == 403


def test_medical_updates_after_approval_keep_state_and_effective_revisions(services, ids, clock):
    ready(services, ids, clock, prescription=True)
    s, d, p = services["records"], ids["metge.a"], ids["patient.a"]
    s.validate(d, p)
    before = snapshot(services, ids)
    s.review(d, p, ReviewData(replace(data(clock), notes="Correcció mèdica"), True, True, False))
    services["monitoring"].configure_threshold(
        d, p, before["sign_id"], ThresholdData(58, 105, "HIGH")
    )
    after = snapshot(services, ids)
    assert after["record"]["status"] == "VALIDATED"
    assert after["record"]["validated_at"] == before["record"]["validated_at"]
    assert after["prescriptions"] == before["prescriptions"]
    assert after["visits"] == before["visits"] and not after["monitoring_active"]
    new_id = services["medication"].create(d, p, PrescriptionData("Nou fictici", 1, "u", (900,)))
    assert (
        next(x for x in snapshot(services, ids)["prescriptions"] if x["id"] == new_id)["status"]
        == "ACTIVE"
    )
    with pytest.raises(InvalidTransition):
        services["medication"].update_proposal(d, new_id, PrescriptionData("No", 2, "u", (900,)))


def test_http_tests_results_proposal_corrections_and_localized_errors(
    client, login, services, ids, clock
):
    view = pending(services, ids, clock)
    login("metge.a")
    base = f"/medical/patients/{ids['patient.a']}"
    prescription = services["medication"].create(
        ids["metge.a"], ids["patient.a"], PrescriptionData("Fictici", 1, "u", (480,))
    )
    edit = base + f"/prescriptions/{prescription}/edit"
    assert (
        post(
            client,
            edit,
            {"name": "Corregit", "dose": "text", "dose_unit": "u", "hours": "08:00"},
            source=base,
        ).status_code
        == 422
    )
    assert (
        post(
            client,
            edit,
            {"name": "Corregit", "dose": "2", "dose_unit": "u", "hours": "08:00, 08:00"},
            source=base,
        ).status_code
        == 422
    )
    assert (
        post(
            client,
            edit,
            {"name": "Corregit", "dose": "2", "dose_unit": "u", "hours": "09:00"},
            source=base,
        ).status_code
        == 303
    )
    assert snapshot(services, ids)["prescriptions"][0]["name"] == "Corregit"
    assert (
        post(client, base + f"/prescriptions/{prescription}/withdraw", source=base).status_code
        == 303
    )
    assert (
        post(client, base + "/record/tests", {"tests_request": " "}, source=base).status_code == 422
    )
    assert (
        post(
            client, base + "/record/tests", {"tests_request": "Anàlisi fictícia"}, source=base
        ).status_code
        == 303
    )
    assert "Pendent de proves" in client.get(base).get_data(as_text=True)
    assert post(client, base + "/record/resume", source=base).status_code == 409
    assert (
        post(client, base + "/record/results", {"tests_results": " "}, source=base).status_code
        == 422
    )
    response = post(
        client,
        base + "/record/results",
        {"tests_results": "Resultats", "visit_at": "2027-03-28T02:30"},
        source=base,
    )
    assert response.status_code == 422 and "no existeix" in response.get_data(as_text=True)
    assert (
        post(client, base + f"/visits/{view['visits'][0]['id']}/complete", source=base).status_code
        == 303
    )
    assert (
        post(
            client,
            base + "/record/results",
            {"tests_results": "Resultats ficticis", "visit_at": "2027-01-03T11:00"},
            source=base,
        ).status_code
        == 303
    )
    assert post(client, base + "/record/resume", source=base).status_code == 303
    assert snapshot(services, ids)["record"]["tests_results"] == "Resultats ficticis"
    response = post(
        client,
        base + "/thresholds",
        {"minimum": "text", "maximum": "100", "risk": "LOW"},
        source=base,
    )
    assert response.status_code == 422 and "Escriu un nombre vàlid" in response.get_data(
        as_text=True
    )
    response = post(
        client,
        base + "/thresholds",
        {"minimum": "60", "maximum": "100", "risk": "INVENTED"},
        source=base,
    )
    assert response.status_code == 422 and "Tria un nivell de risc" in response.get_data(
        as_text=True
    )
    assert post(client, base + "/unknown", source=base).status_code == 404
    assert post(client, base + "/visits/999999/complete", source=base).status_code == 404
    assert post(client, base + "/prescriptions/999999/edit", source=base).status_code == 404


def test_pending_patient_cannot_see_proposals_and_dashboard_empty(services, ids, clock):
    from src.app.models import User

    pending(services, ids, clock)
    services["medication"].create(
        ids["metge.a"], ids["patient.a"], PrescriptionData("Proposta privada", 1, "u", (480,))
    )
    view = services["queries"].patient_view(ids["pacient.a"], ids["patient.a"])
    assert view["prescriptions"] == []
    with services["sessions"].begin() as session:
        doctor = User(
            email="empty@example.test",
            password_hash="fictitious",
            role="DOCTOR",
            name="Metge sense pacients",
            phone="123456789",
            created_at=clock.now(),
        )
        session.add(doctor)
        session.flush()
        doctor_id = doctor.id
    assert services["queries"].dashboard(doctor_id) == {
        "patients": [],
        "total": 0,
        "pending": 0,
        "visit_requests": [],
        "alerts": [],
    }


def test_clinical_unique_indexes_and_incomplete_prescription_block_approval(services, ids, clock):
    ready(services, ids, clock, prescription=True)
    view = snapshot(services, ids)
    with services["sessions"]() as session:
        record_id = view["record"]["id"]
        revision_id = session.scalar(
            select(PrescriptionRevision.id)
            .join(Prescription)
            .where(Prescription.patient_id == ids["patient.a"])
        )
        prescription_id = view["prescriptions"][0]["id"]
    invalid_sql = [
        f"INSERT INTO medical_record (patient_id) VALUES ({ids['patient.a']})",
        f"INSERT INTO medication_schedule (revision_id,minute_of_day) VALUES ({revision_id},480)",
        "INSERT INTO prescription_revision (prescription_id,revision_number,name,dose,dose_unit) "
        f"VALUES ({prescription_id},2,'Duplicitat',1,'u')",
        "INSERT INTO threshold (patient_id,vital_sign_id,minimum,maximum,risk) "
        f"VALUES ({ids['patient.a']},{view['sign_id']},60,100,'LOW')",
    ]
    for sql in invalid_sql:
        with pytest.raises(IntegrityError):
            with services["sessions"].begin() as session:
                session.execute(text(sql))
    with services["sessions"].begin() as session:
        session.add(
            MedicalVisit(
                record_id=record_id,
                doctor_id=ids["metge.a"],
                scheduled_at=clock.now() + timedelta(days=5),
            )
        )
    with pytest.raises(IntegrityError):
        with services["sessions"].begin() as session:
            session.add(
                MedicalVisit(
                    record_id=record_id,
                    doctor_id=ids["metge.a"],
                    scheduled_at=clock.now() + timedelta(days=6),
                )
            )
    # A true confirmation flag cannot conceal a prescription missing schedules.
    with services["sessions"].begin() as session:
        session.execute(
            text("DELETE FROM medication_schedule WHERE revision_id=:id"), {"id": revision_id}
        )
    before = snapshot(services, ids)
    with pytest.raises(InvalidData):
        services["records"].validate(ids["metge.a"], ids["patient.a"])
    assert snapshot(services, ids) == before


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE medical_record SET status = 'INVALID'",
        "UPDATE medical_record SET status = 'VALIDATED' WHERE status = 'DRAFT'",
        "UPDATE medical_record SET patient_id = 99999",
        "UPDATE medical_record SET no_medication = 2",
        "UPDATE medical_visit SET is_simulated = 0",
        "UPDATE medical_visit SET status = 'SCHEDULED' WHERE status = 'COMPLETED'",
        "UPDATE prescription SET status = 'WITHDRAWN'",
        "UPDATE prescription_revision SET dose = 0",
        "UPDATE medication_schedule SET minute_of_day = 1440",
        "UPDATE threshold SET minimum = maximum",
        "UPDATE threshold SET risk = 'LOW', notify_emergency = 1",
    ],
)
def test_clinical_database_constraints(services, sql):
    with pytest.raises(IntegrityError):
        with services["sessions"].begin() as session:
            session.execute(text(sql))
    with services["sessions"]() as session:
        assert session.execute(text("PRAGMA foreign_key_check")).all() == []
        assert session.scalar(select(func.count(MedicalRecord.id))) == 2
