import sqlite3

from sqlalchemy import event
from sqlalchemy.orm import sessionmaker


def configure_persistence(engine):
    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _record):
        if isinstance(connection, sqlite3.Connection):
            previous = connection.autocommit
            connection.autocommit = True
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
            connection.autocommit = previous

    return sessionmaker(bind=engine, expire_on_commit=False)
