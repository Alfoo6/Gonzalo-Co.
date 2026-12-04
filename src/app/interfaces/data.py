from dataclasses import dataclass
from datetime import date

from flask_login import UserMixin


@dataclass(frozen=True)
class UserData(UserMixin):
    id: int
    email: str
    role: str
    name: str


@dataclass(frozen=True)
class ProfileData:
    name: str
    phone: str | None = None
    birth_date: date | None = None


@dataclass(frozen=True)
class ProfileView:
    account: UserData
    data: ProfileData
    doctor_name: str | None = None


def user_data(user):
    return UserData(user.id, user.email, user.role, user.name)
