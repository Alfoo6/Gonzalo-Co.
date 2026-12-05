from ..models import Alert


class AlertFactory:
    """Simple Factory: only the authorized MEDICAL variant is implemented."""

    def build(self, measurement, threshold, doctor_id, at):
        return Alert(
            measurement_id=measurement.id,
            kind="MEDICAL",
            risk=threshold.risk,
            status="PENDING",
            value_snapshot=measurement.value,
            unit_snapshot=measurement.unit,
            minimum_snapshot=threshold.minimum,
            maximum_snapshot=threshold.maximum,
            message="Mesura simulada fora de l'interval configurat. Pendent de revisió mèdica.",
            created_at=at,
            doctor_recipient_id=doctor_id,
        )
