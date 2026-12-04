from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import InputRequired, Length


class LoginForm(FlaskForm):
    email = StringField(
        "Correu electrònic",
        validators=[
            InputRequired("Escriu el correu electrònic."),
            Length(max=254, message="El correu no pot superar els 254 caràcters."),
        ],
    )
    password = PasswordField(
        "Contrasenya",
        validators=[
            InputRequired("Escriu la contrasenya."),
            Length(max=256, message="La contrasenya no pot superar els 256 caràcters."),
        ],
    )
    submit = SubmitField("Entrar a SeniorLife")


class LogoutForm(FlaskForm):
    pass
