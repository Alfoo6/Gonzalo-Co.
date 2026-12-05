from ..interfaces.notification import NotificationData


class InAppNotificationStrategy:
    def prepare(self, alert, recipient, at):
        return NotificationData("IN_APP", recipient.name, alert.message, at)
