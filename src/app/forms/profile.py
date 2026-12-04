from flask_wtf import FlaskForm
from wtforms import DateField, StringField, SubmitField
from wtforms.validators import InputRequired, Length, Optional

from ..interfaces.data import ProfileData
from ..services.errors import InvalidData
from ..services.profile import validate_profile


class LocalizedDateField(DateField):
    def process_formdata(self, valuelist):
        try:
            super().process_formdata(valuelist)
        except ValueError:
            raise ValueError("Escriu una data de naixement vàlida.") from None


class ProfileForm(FlaskForm):
    name = StringField(
        "Nom i cognoms",
        validators=[
            InputRequired("Escriu el teu nom."),
            Length(max=120, message="Màxim 120 caràcters."),
        ],
    )
    phone = StringField(
        "Telèfon",
        validators=[Optional(), Length(max=16, message="Màxim 15 dígits i un prefix + opcional.")],
    )
    birth_date = LocalizedDateField(
        "Data de naixement",
        validators=[Optional()],
        format="%Y-%m-%d",
        render_kw={"autocomplete": "bday"},
    )
    submit = SubmitField("Desar els canvis")

    def profile_data(self):
        return ProfileData(self.name.data or "", self.phone.data, self.birth_date.data)

    def validate_for(self, role, today):
        valid = self.validate_on_submit()
        if valid:
            try:
                validate_profile(self.profile_data(), role, today)
            except InvalidData as error:
                for field, message in error.errors.items():
                    getattr(self, field).errors.append(message)
                return False
        return valid
