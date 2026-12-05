from datetime import datetime

import pytest

from src.app.interfaces.medical import PrescriptionData, RecordData, ThresholdData
from src.app.services.errors import InvalidData
from src.app.services.medical_records import clean_record
from src.app.services.medication import validate_prescription
from src.app.services.monitoring import validate_threshold
from src.app.time_utils import MADRID, visit_instant


@pytest.mark.parametrize(
    "dose,unit,minutes",
    [
        (0, "u", (480,)),
        (-1, "u", (480,)),
        (float("nan"), "u", (480,)),
        (float("inf"), "u", (480,)),
        (1, " ", (480,)),
        (1, "u", ()),
        (1, "u", (480, 480)),
        (1, "u", (-1,)),
        (1, "u", (1440,)),
        (1, "u", (480.5,)),
    ],
)
def test_invalid_prescription(dose, unit, minutes):
    with pytest.raises(InvalidData):
        validate_prescription(PrescriptionData("Fictici", dose, unit, minutes))


@pytest.mark.parametrize(
    "low,high,risk",
    [
        (60, 60, "LOW"),
        (100, 60, "HIGH"),
        (0, 100, "LOW"),
        (-1, 100, "LOW"),
        (float("nan"), 100, "LOW"),
        (60, float("inf"), "LOW"),
        (60, 100, "UNKNOWN"),
    ],
)
def test_invalid_threshold(low, high, risk):
    with pytest.raises(InvalidData):
        validate_threshold(ThresholdData(low, high, risk))


def test_present_draft_fields_valid_and_timezone_policy():
    with pytest.raises(InvalidData):
        clean_record(RecordData(notes="x" * 10001))
    with pytest.raises(InvalidData):
        clean_record(RecordData(planned_visit_at=datetime(2026, 12, 4)))
    with pytest.raises(ValueError, match="no existeix"):
        visit_instant(datetime(2027, 3, 28, 2, 30))
    ambiguous = visit_instant(datetime(2027, 10, 31, 2, 30))
    assert ambiguous.astimezone(MADRID).fold == 0
    assert ambiguous.astimezone(MADRID).strftime("%z") == "+0200"
    clean = validate_prescription(PrescriptionData(" Fictici ", 1.5, " u ", (1200, 480)))
    assert clean.name == "Fictici" and clean.minutes == (480, 1200)
