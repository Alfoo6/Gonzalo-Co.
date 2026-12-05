from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from ..forms.medication import IntakeForm
from .core import components

bp = Blueprint("medication", __name__, url_prefix="/medication")


def overview_page(*, form=None, status=200):
    services = components()
    patient_id = services["queries"].own_patient_id(current_user.id)
    return render_template(
        "medication/overview.html",
        day=services["medication"].daily_view(current_user.id, patient_id),
        view=services["queries"].patient_view(current_user.id, patient_id),
        form=form or IntakeForm(),
    ), status


@bp.get("")
@login_required
def overview():
    return overview_page()


@bp.post("/<int:prescription_id>/intakes")
@login_required
def intake(prescription_id):
    # Check role before parsing client-controlled form values.
    components()["queries"].own_patient_id(current_user.id)
    form = IntakeForm()
    if not form.validate_on_submit():
        return overview_page(form=form, status=422)
    taken = form.taken.data == "yes"
    components()["medication"].set_intake(
        current_user.id, prescription_id, form.day.data, form.minute.data, taken
    )
    flash("Presa registrada." if taken else "Marca desfeta. La presa queda pendent.", "success")
    return redirect(url_for("medication.overview"), code=303)
