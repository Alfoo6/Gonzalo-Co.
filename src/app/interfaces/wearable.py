from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class SimulationCommand:
    event_id: str
    device_id: int
    vital_sign_id: int
    mode: str


@dataclass(frozen=True)
class MeasurementEvent:
    event_id: str
    device_id: int
    vital_sign_id: int
    simulation_mode: str
    value: float
    unit: str
    measured_at: datetime


@dataclass(frozen=True)
class MeasurementResult:
    id: int
    value: float
    unit: str
    alert_ids: tuple[int, ...]
    repeated: bool


class WearableSimulator(Protocol):
    def generate(self, command, sign, threshold, at: datetime) -> MeasurementEvent: ...
