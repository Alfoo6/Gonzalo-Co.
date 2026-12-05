from dataclasses import dataclass
from datetime import datetime

VISIT_REASONS = {
    "GENERAL": (
        "Revisió general",
        "Vull comentar com em trobo i revisar la meva salut.",
        "heart-pulse",
    ),
    "MEDICATION": ("Dubtes sobre la medicació", "Tinc una pregunta sobre el que prenc.", "pill"),
    "UNWELL": ("No em trobo bé", "Vull explicar al metge què em passa.", "heart-handshake"),
    "OTHER": ("Altres consultes", "Vull parlar d'una altra qüestió.", "message-circle"),
}
VISIT_MODALITIES = {"VIDEO": "Videotrucada", "IN_PERSON": "Presencial"}


@dataclass(frozen=True)
class VisitRequestData:
    reason: str
    modality: str
    note: str | None = None


@dataclass(frozen=True)
class VisitResponseData:
    scheduled_at: datetime
    response_note: str | None = None
