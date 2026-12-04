import os


class DevelopmentConfig:
    SECRET_KEY = None
    SQLALCHEMY_DATABASE_URI = "sqlite:///seniorlife.sqlite"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"autocommit": False, "timeout": 5}}
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False  # Demo exclusivament a HTTP local.
    MAX_CONTENT_LENGTH = 64 * 1024
    TIMEZONE = "Europe/Madrid"


class TestingConfig(DevelopmentConfig):
    TESTING = True
    SECRET_KEY = "fictitious-test-key-only"


def environment_config():
    values = {"SECRET_KEY": os.environ.get("SENIORLIFE_SECRET_KEY")}
    if uri := os.environ.get("SENIORLIFE_DATABASE_URL"):
        values["SQLALCHEMY_DATABASE_URI"] = uri
    return values
