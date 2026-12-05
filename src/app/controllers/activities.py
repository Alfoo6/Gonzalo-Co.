from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..forms.activities import JoinGroupForm, LeaveGroupForm
from ..services.activities import CATEGORIES
from .core import components

bp = Blueprint("activities", __name__, url_prefix="/activities")


def own_patient():
    return components()["queries"].own_patient_id(current_user.id)


@bp.get("")
@login_required
def overview():
    patient_id = own_patient()
    tab = request.args.get("tab", "mine")
    if tab not in {"mine", "discover"}:
        abort(404)
    query, category = request.args.get("q", ""), request.args.get("category", "")
    service = components()["activities"]
    return render_template(
        "activities/overview.html",
        groups=service.groups(
            current_user.id, patient_id, query=query, category=category, mine=tab == "mine"
        ),
        upcoming=service.upcoming(current_user.id, patient_id),
        categories=CATEGORIES,
        tab=tab,
        query=query,
        category=category,
    )


def detail_page(group_id, *, leave_form=None, status=200):
    view = components()["activities"].detail(current_user.id, own_patient(), group_id)
    return render_template(
        "activities/detail.html",
        group=view,
        join_form=JoinGroupForm(),
        leave_form=leave_form or LeaveGroupForm(),
    ), status


@bp.get("/groups/<int:group_id>")
@login_required
def detail(group_id):
    return detail_page(group_id)


@bp.post("/groups/<int:group_id>/join")
@login_required
def join(group_id):
    patient_id = own_patient()
    if set(request.form) - {"csrf_token", "submit"}:
        abort(403)
    form = JoinGroupForm()
    if not form.validate_on_submit():
        abort(422)
    components()["activities"].set_membership(current_user.id, patient_id, group_id, joined=True)
    flash("Ja formes part del grup! Les seves pròximes activitats són a la teva agenda.", "success")
    return redirect(url_for("activities.detail", group_id=group_id), code=303)


@bp.post("/groups/<int:group_id>/leave")
@login_required
def leave(group_id):
    patient_id = own_patient()
    if set(request.form) - {"csrf_token", "submit", "confirm"}:
        abort(403)
    form = LeaveGroupForm()
    if not form.validate_on_submit():
        return detail_page(group_id, leave_form=form, status=422)
    components()["activities"].set_membership(current_user.id, patient_id, group_id, joined=False)
    flash("Has sortit del grup. Les seves activitats ja no apareixen a la teva agenda.", "success")
    return redirect(url_for("activities.overview"), code=303)
