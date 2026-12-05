import math
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.app.interfaces.wearable import SimulationCommand
from src.app.services.errors import SimulationUnavailable
from src.app.simulators.manual_wearable import ManualWearableSimulator


def test_extreme_intervals_are_finite_or_explicitly_unavailable():
    sign = SimpleNamespace(id=1, unit="bpm")
    at = datetime(2026, 12, 5, tzinfo=UTC)
    c = SimulationCommand(str(uuid4()), 1, 1, "NORMAL")
    simulator = ManualWearableSimulator()
    t = SimpleNamespace(minimum=1e308, maximum=1.7e308)
    e = simulator.generate(c, sign, t, at)
    assert math.isfinite(e.value) and t.minimum <= e.value <= t.maximum
    # There is no positive finite float outside this maximal valid interval.
    t = SimpleNamespace(
        minimum=math.nextafter(0, 1), maximum=float.fromhex("0x1.fffffffffffffp+1023")
    )
    with pytest.raises(SimulationUnavailable):
        simulator.generate(SimulationCommand(c.event_id, 1, 1, "OUTSIDE"), sign, t, at)
