from pathlib import Path
from zoneinfo import ZoneInfo

from flask import Flask, redirect, render_template, request, url_for
from flask_login import current_user
from flask_wtf.csrf import CSRFError
from sqlalchemy.exc import IntegrityError, OperationalError
from werkzeug.exceptions import HTTPException

from .config import DevelopmentConfig, environment_config
from .extensions import csrf, db, login_manager, migrate
from .forms.auth import LogoutForm
from .interfaces.clock import SystemClock
from .persistence import configure_persistence
from .services.auth import AuthService
from .services.errors import DomainError
from .services.profile import ProfileService


def create_app(config=None, *, clock=None) -> Flask:
    app = Flask(__name__, instance_path=str(Path(__file__).resolve().parents[2] / "instance"))
    app.config.from_object(DevelopmentConfig)
    app.config.update(environment_config())
    if config:
        app.config.update(config)
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("Defineix SENIORLIFE_SECRET_KEY abans d'arrencar SeniorLife.")
    ZoneInfo(app.config["TIMEZONE"])
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    with app.app_context():
        from . import models  # noqa: F401

        sessions = configure_persistence(db.engine)
    app_clock = clock or SystemClock()
    app.extensions["seniorlife"] = {
        "sessions": sessions,
        "clock": app_clock,
        "auth": AuthService(sessions),
        "profile": ProfileService(sessions, app_clock),
    }

    @login_manager.user_loader
    def load_user(user_id):
        try:
            user_id = int(user_id)
        except (ValueError, TypeError):
            return None
        return app.extensions["seniorlife"]["auth"].load_user(user_id)

    @login_manager.unauthorized_handler
    def unauthorized():
        return redirect(url_for("auth.login"))

    from .controllers import auth, core

    app.register_blueprint(auth.bp)
    app.register_blueprint(core.bp)

    @app.context_processor
    def shared_context():
        return {"logout_form": LogoutForm()}

    @app.after_request
    def response_headers(response):
        if current_user.is_authenticated or request.endpoint == "auth.login":
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        return response

    @app.errorhandler(DomainError)
    def domain_error(error):
        return render_template(
            "errors/error.html", message=error.message, status=error.status_code
        ), error.status_code

    @app.errorhandler(CSRFError)
    def csrf_error(error):
        return render_template(
            "errors/error.html",
            status=400,
            message="El formulari ha caducat. Torna a obrir-lo i prova-ho.",
        ), 400

    @app.errorhandler(OperationalError)
    def database_error(error):
        app.logger.error("Error temporal de base de dades", exc_info=error)
        return render_template(
            "errors/error.html",
            status=503,
            message="No podem desar ara. Torna-ho a provar d'aquí a un moment.",
        ), 503

    @app.errorhandler(IntegrityError)
    def conflict_error(error):
        return render_template(
            "errors/error.html",
            status=409,
            message="Les dades entren en conflicte. Revisa-les i torna-ho a provar.",
        ), 409

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {
            403: "No tens permís per fer aquesta acció.",
            404: "Aquest contingut no està disponible.",
        }
        return render_template(
            "errors/error.html",
            status=error.code,
            message=messages.get(error.code, "No s'ha pogut completar l'acció."),
        ), error.code

    @app.errorhandler(500)
    def server_error(error):
        return render_template(
            "errors/error.html",
            status=500,
            message="Hi ha hagut un problema. Torna-ho a provar més tard.",
        ), 500

    return app
