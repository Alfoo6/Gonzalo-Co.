from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from ..forms.visits import VisitRequestForm, VisitScheduleForm
from ..interfaces.visits import VISIT_REASONS
from ..services.errors import InvalidData
from .core import components
from .medical_records import attach_errors

bp = Blueprint("visits", __name__)


@bp.route("/health/visit-request", methods=["GET", "POST"])
@login_required
def request_visit():
    patient_id = components()["queries"].own_patient_id(current_user.id)
    form, status = VisitRequestForm(), 200
    if form.is_submitted():
        status = 422
        if form.validate_on_submit():
            try:
                components()["visits"].request(current_user.id, patient_id, form.request_data())
            except InvalidData as error:
                attach_errors(form, error)
            else:
                flash(
                    "Hem enviat la teva sol·licitud al metge. Veuràs la resposta aquí, a Salut.",
                    "success",
                )
                return redirect(
                    url_for("medical_records.overview", _anchor="visit-requests"), code=303
                )
    return render_template("visits/request.html", form=form, reasons=VISIT_REASONS), status


@bp.route("/medical/visit-requests/<int:visit_id>/schedule", methods=["GET", "POST"])
@login_required
def schedule(visit_id):
    visit = components()["visits"].get_request(current_user.id, visit_id)
    form, status = VisitScheduleForm(), 200
    if form.is_submitted():
        status = 422
        if form.validate_on_submit():
            try:
                components()["visits"].schedule(current_user.id, visit_id, form.response_data())
            except InvalidData as error:
                attach_errors(form, error)
            else:
                flash(
                    "Visita programada. El pacient ja pot consultar la resposta a Salut.", "success"
                )
                return redirect(
                    url_for(
                        "medical.patient_detail",
                        patient_id=visit["patient_id"],
                        _anchor="visit-requests",
                    ),
                    code=303,
                )
    return render_template("visits/schedule.html", visit=visit, form=form), status
