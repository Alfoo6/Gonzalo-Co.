from sqlalchemy import select
from werkzeug.security import check_password_hash, generate_password_hash

from ..interfaces.data import user_data
from ..models import User
from .errors import InvalidCredentials


class AuthService:
    def __init__(self, sessions):
        self.sessions = sessions
        self._dummy_hash = generate_password_hash("unused-fictitious-password")

    def authenticate(self, email: str, password: str):
        """Lectura: credencials correctes → compte; error genèric sense canvis."""
        with self.sessions() as session:
            user = session.scalar(select(User).where(User.email == email.strip().lower()))
            valid = check_password_hash(user.password_hash if user else self._dummy_hash, password)
            if not user or not valid:
                raise InvalidCredentials()
            return user_data(user)

    def load_user(self, user_id):
        with self.sessions() as session:
            user = session.get(User, user_id)
            return user_data(user) if user else None
