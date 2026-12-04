from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import BigInteger, Column, MetaData, Table, insert, select
from sqlalchemy.exc import StatementError

from src.app.extensions import db
from src.app.models.types import UTCInstant
from src.app.time_utils import local_date


def test_utc_round_trip_integer_microseconds(app, clock):
    """Instant Madrid i anterior a epoch: cap precisió ni offset perduts."""
    with app.app_context():
        table = Table(
            "instant_test",
            MetaData(),
            Column("id", BigInteger, primary_key=True),
            Column("instant", UTCInstant),
        )
        table.create(db.engine)
        for index, value in enumerate(
            (
                datetime(2026, 12, 4, 23, 45, 12, 345678, tzinfo=ZoneInfo("Europe/Madrid")),
                datetime(1969, 12, 31, 23, 59, 59, 999999, tzinfo=UTC),
            )
        ):
            with db.engine.begin() as connection:
                connection.execute(insert(table).values(id=index, instant=value))
                restored = connection.scalar(select(table.c.instant).where(table.c.id == index))
                assert restored == value.astimezone(UTC) and restored.tzinfo == UTC
        with pytest.raises(StatementError):
            with db.engine.begin() as connection:
                connection.execute(insert(table).values(id=3, instant=datetime(2026, 1, 1)))
    clock.value = datetime(2026, 12, 4, 23, 30, tzinfo=UTC)
    assert str(local_date(clock)) == "2026-12-05"
