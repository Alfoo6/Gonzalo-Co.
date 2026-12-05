from dataclasses import asdict

from sqlalchemy import select

from ..factories.alert_factory import AlertFactory
from ..interfaces.notification import NotificationStrategy
from ..models import Alert, IoTDevice, Measurement, Notification, User
from .access import AccessPolicy
from .errors import NotFound


class AlertService:
    def __init__(self, sessions, clock, factory: AlertFactory, strategy: NotificationStrategy):
        self.sessions, self.clock = sessions, clock
        self.factory, self.strategy = factory, strategy

    def build_for_measurement(self, session, measurement, threshold, doctor_id, at):
        """Internal: snapshot + simulated notification, no independent commit."""
        if threshold.minimum <= measurement.value <= threshold.maximum:
            return ()
        alert = self.factory.build(measurement, threshold, doctor_id, at)
        session.add(alert)
        session.flush()
        data = self.strategy.prepare(alert, session.get(User, doctor_id), at)
        session.add(Notification(alert_id=alert.id, is_simulated=True, **asdict(data)))
        return (alert.id,)

    def review(self, actor_id, alert_id):
        """Assigned doctor only. Repeated review preserves the original instant."""
        with self.sessions.begin() as session:
            row = session.execute(
                select(Alert, IoTDevice.patient_id)
                .join(Measurement, Measurement.id == Alert.measurement_id)
                .join(IoTDevice, IoTDevice.id == Measurement.device_id)
                .where(Alert.id == alert_id)
            ).first()
            if not row:
                raise NotFound()
            alert, patient_id = row
            AccessPolicy.require_assigned_doctor(session, actor_id, patient_id)
            if alert.status == "PENDING":
                alert.status, alert.reviewed_at, alert.reviewed_by_id = (
                    "REVIEWED",
                    self.clock.now(),
                    actor_id,
                )
            return patient_id
