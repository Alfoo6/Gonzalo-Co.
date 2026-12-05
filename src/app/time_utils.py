from datetime import UTC, datetime
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def local_date(clock):
    return clock.now().astimezone(MADRID).date()


def visit_instant(value):
    """Hora local de formulari → UTC; rebutja hores inexistents, fold=0 si ambigua."""
    if value is None:
        return None
    aware = value.replace(tzinfo=MADRID, fold=0)
    instant = aware.astimezone(UTC)
    if instant.astimezone(MADRID).replace(tzinfo=None) != value:
        raise ValueError("Aquesta hora no existeix pel canvi d'hora. Tria'n una altra.")
    return instant
