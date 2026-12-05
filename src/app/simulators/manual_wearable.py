import math

from ..interfaces.wearable import MeasurementEvent
from ..services.errors import SimulationUnavailable


class ManualWearableSimulator:
    """Pure cardiac demonstration. No random values, writes or background work."""

    def generate(self, command, sign, threshold, at):
        if command.mode == "NORMAL":
            value = threshold.minimum / 2 + threshold.maximum / 2
        else:
            # Below a strictly positive minimum always offers a valid outside value,
            # except at the smallest representable positive float.
            value = threshold.minimum / 2
            if value <= 0:
                value = math.nextafter(threshold.maximum, math.inf)
            if not math.isfinite(value) or threshold.minimum <= value <= threshold.maximum:
                raise SimulationUnavailable()
        return MeasurementEvent(
            command.event_id, command.device_id, sign.id, command.mode, value, sign.unit, at
        )
