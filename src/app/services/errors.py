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
