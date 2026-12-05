from uuid import uuid4

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from flask_wtf import FlaskForm

from ..forms.medical import PrescriptionForm, ResultsForm, ReviewForm, TestsForm, ThresholdForm
from ..forms.monitoring import SimulationForm, StateForm
from ..interfaces.wearable import SimulationCommand
from ..services.errors import InvalidData
from .core import components
from .medical_records import attach_errors

bp = Blueprint("medical", __name__, url_prefix="/medical")


@bp.get("")
@bp.get("/patients")
@login_required
def dashboard():
    return render_template(
        "medical/dashboard.html", view=components()["queries"].dashboard(current_user.id)
    )


def detail(patient_id, *, failed=None, form=None, status=200):
    view = components()["queries"].patient_view(current_user.id, patient_id, doctor=True)
    review_values = view["record"].copy()
    review_values.pop("planned_visit_at")
    review_values["no_treatment"] = (
        view["record"]["medication_reviewed"] and not view["prescriptions"]
    )
    forms = {
        "record/review": ReviewForm(formdata=None, data=review_values),
        "record/tests": TestsForm(formdata=None),
        "record/results": ResultsForm(
            formdata=None, data={"tests_results": view["record"]["tests_results"]}
        ),
        "prescriptions": PrescriptionForm(formdata=None),
        "thresholds": ThresholdForm(formdata=None, data=view["threshold"] or {"risk": "LOW"}),
        "simple": FlaskForm(formdata=None),
        "simulation": SimulationForm(formdata=None, data={"event_id": str(uuid4())}),
    }
    for p in view["prescriptions"]:
        edit_form = PrescriptionForm(formdata=None, data=p)
        for field in edit_form:
            field.id = f"prescription-{p['id']}-{field.name}"
        forms[f"prescription/{p['id']}"] = edit_form
    if failed:
        if failed.startswith("prescription/"):
            for field in form:
                field.id = f"prescription-{failed.split('/')[1]}-{field.name}"
        forms[failed] = form
    return render_template(
        "medical/patient_detail.html", view=view, forms=forms, failed=failed
    ), status


@bp.get("/patients/<int:patient_id>")
@login_required
def patient_detail(patient_id):
    return detail(patient_id)


@bp.post("/patients/<int:patient_id>/<path:action>")
@login_required
def action(patient_id, action):
    view = components()["queries"].patient_view(current_user.id, patient_id, doctor=True)
    form_types = {
        "record/review": ReviewForm,
        "record/tests": TestsForm,
        "record/results": ResultsForm,
        "record/resume": FlaskForm,
        "record/validate": FlaskForm,
        "prescriptions": PrescriptionForm,
        "thresholds": ThresholdForm,
    }
    if action not in form_types:
        abort(404)
    form = form_types[action]()
    if form.validate_on_submit():
        records = components()["records"]
        try:
            if action == "record/review":
                records.review(
                    current_user.id,
                    patient_id,
                    form.review_data(view["record"]["planned_visit_at"]),
                )
            elif action == "record/tests":
                records.request_tests(current_user.id, patient_id, form.tests_request.data)
            elif action == "record/results":
                records.provide_results(
                    current_user.id, patient_id, form.tests_results.data, form.visit_instant()
                )
            elif action == "record/resume":
                records.resume_review(current_user.id, patient_id)
            elif action == "record/validate":
                records.validate(current_user.id, patient_id)
            elif action == "prescriptions":
                components()["medication"].create(
                    current_user.id, patient_id, form.prescription_data()
                )
            elif action == "thresholds":
                components()["monitoring"].configure_threshold(
                    current_user.id, patient_id, view["sign_id"], form.threshold_data()
                )
        except InvalidData as error:
            attach_errors(form, error)
        else:
            flash("L'operació mèdica s'ha desat.", "success")
            return redirect(url_for("medical.patient_detail", patient_id=patient_id), code=303)
    return detail(patient_id, failed=action, form=form, status=422)


@bp.post("/patients/<int:patient_id>/visits/<int:visit_id>/complete")
@login_required
def complete_visit(patient_id, visit_id):
    view = components()["queries"].patient_view(current_user.id, patient_id, doctor=True)
    if visit_id not in {v["id"] for v in view["visits"]}:
        abort(404)
    components()["records"].complete_visit(current_user.id, visit_id)
    flash("Videoconsulta simulada completada. No s'ha fet cap connexió real.", "success")
    return redirect(url_for("medical.patient_detail", patient_id=patient_id), code=303)


@bp.post("/patients/<int:patient_id>/prescriptions/<int:prescription_id>/<operation>")
@login_required
def proposal(patient_id, prescription_id, operation):
    components()["queries"].require_prescription(current_user.id, patient_id, prescription_id)
    if operation == "withdraw":
        components()["medication"].withdraw(current_user.id, prescription_id)
    elif operation == "edit":
        form = PrescriptionForm()
        if not form.validate_on_submit():
            return detail(
                patient_id, failed=f"prescription/{prescription_id}", form=form, status=422
            )
        try:
            components()["medication"].update(
                current_user.id, prescription_id, form.prescription_data()
            )
        except InvalidData as error:
            attach_errors(form, error)
            return detail(
                patient_id, failed=f"prescription/{prescription_id}", form=form, status=422
            )
    else:
        abort(404)
    flash(
        "Tractament actualitzat. Es conserven les preses anteriors al canvi. "
        "Si és una proposta, torna a confirmar-ne la revisió.",
        "success",
    )
    return redirect(
        url_for("medical.patient_detail", patient_id=patient_id, _anchor="treatment"), code=303
    )


@bp.post("/patients/<int:patient_id>/connection")
@login_required
def connection(patient_id):
    view = components()["queries"].patient_view(current_user.id, patient_id, doctor=True)
    form = StateForm()
    if not form.validate_on_submit():
        abort(422)
    if not view["device"]:
        abort(404)
    components()["monitoring"].set_connection(
        current_user.id, view["device"]["id"], form.state.data == "yes"
    )
    flash("Connexió simulada actualitzada. L'activació correspon al pacient.", "success")
    return redirect(
        url_for("medical.patient_detail", patient_id=patient_id, _anchor="monitoring"), code=303
    )


@bp.post("/patients/<int:patient_id>/simulate")
@login_required
def simulate(patient_id):
    view = components()["queries"].patient_view(current_user.id, patient_id, doctor=True)
    form = SimulationForm()
    if not form.validate_on_submit():
        return detail(patient_id, failed="simulation", form=form, status=422)
    if not view["device"]:
        abort(404)
    try:
        result = components()["measurements"].simulate(
            current_user.id,
            patient_id,
            SimulationCommand(
                form.event_id.data, view["device"]["id"], view["sign_id"], form.mode.data
            ),
        )
    except InvalidData as error:
        attach_errors(form, error)
        return detail(patient_id, failed="simulation", form=form, status=422)
    flash(
        f"Mesura simulada: {result.value:g} {result.unit}. "
        + ("Alerta mèdica registrada." if result.alert_ids else "Sense alerta."),
        "success",
    )
    return redirect(
        url_for("medical.patient_detail", patient_id=patient_id, _anchor="monitoring"), code=303
    )


@bp.post("/alerts/<int:alert_id>/review")
@login_required
def review_alert(alert_id):
    patient_id = components()["alerts"].review(current_user.id, alert_id)
    flash("Avís revisat. La mesura i la configuració avaluada es conserven.", "success")
    return redirect(
        url_for("medical.patient_detail", patient_id=patient_id, _anchor="alerts"), code=303
    )
