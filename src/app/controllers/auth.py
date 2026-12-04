from flask import Blueprint, current_app, flash, redirect, render_template, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ..forms.auth import LoginForm
from ..services.errors import InvalidCredentials

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("core.home"))
    form = LoginForm()
    if form.validate_on_submit():
        try:
            user = current_app.extensions["seniorlife"]["auth"].authenticate(
                form.email.data, form.password.data
            )
        except InvalidCredentials as error:
            form.password.errors.append(error.message)
        else:
            login_user(user)
            # Destinació fixa: cap redirecció a una URL next no verificada.
            return redirect(url_for("core.home"), code=303)
    status = 422 if form.is_submitted() else 200
    return render_template("auth/login.html", form=form), status


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("Has tancat la sessió correctament.", "success")
    return redirect(url_for("auth.login"), code=303)
