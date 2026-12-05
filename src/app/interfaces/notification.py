from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class NotificationData:
    channel: str
    recipient_label: str
    message: str
    created_at: datetime


class NotificationStrategy(Protocol):
    """Prepare data only; failure aborts the caller's transaction."""

    def prepare(self, alert, recipient, at: datetime) -> NotificationData: ...
