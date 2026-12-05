class DomainError(Exception):
    status_code = 400
    message = "No s'ha pogut completar l'acció."


class InvalidCredentials(DomainError):
    message = "El correu o la contrasenya no són correctes."


class InvalidData(DomainError):
    status_code = 422

    def __init__(self, errors):
        self.errors = errors
        super().__init__(self.message)


class Forbidden(DomainError):
    status_code = 403
    message = "No tens permís per fer aquesta acció."


class NotFound(DomainError):
    status_code = 404
    message = "Aquest contingut no està disponible."


class InvalidTransition(DomainError):
    status_code = 409
    message = "L'estat del registre no permet aquesta acció."


class PreconditionFailed(DomainError):
    status_code = 409

    def __init__(self, message):
        self.message = message
        super().__init__(message)


class Conflict(DomainError):
    status_code = 409
    message = "Aquest esdeveniment ja existeix amb dades diferents. Torna a obrir la pantalla."


class SimulationUnavailable(DomainError):
    status_code = 409
    message = "No hi ha cap valor de demostració disponible per a aquest interval."
