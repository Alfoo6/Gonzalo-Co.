from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RecordData:
    diseases: str | None = None
    no_known_diseases: bool = False
    symptoms: str | None = None
    notes: str | None = None
    declared_medication: str | None = None
    no_medication: bool = False
    planned_visit_at: datetime | None = None


@dataclass(frozen=True)
class ReviewData:
    record: RecordData
    data_reviewed: bool = False
    medication_reviewed: bool = False
    no_treatment: bool = False


@dataclass(frozen=True)
class PrescriptionData:
    name: str
    dose: float
    dose_unit: str
    minutes: tuple[int, ...]


@dataclass(frozen=True)
class ThresholdData:
    minimum: float
    maximum: float
    risk: str
