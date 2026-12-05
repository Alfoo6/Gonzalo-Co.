from flask_wtf import FlaskForm
from wtforms import BooleanField, SubmitField
from wtforms.validators import DataRequired


class JoinGroupForm(FlaskForm):
    submit = SubmitField("Apuntar-m'hi")


class LeaveGroupForm(FlaskForm):
    confirm = BooleanField(
        "Sí, vull sortir d'aquest grup", validators=[DataRequired("Confirma que vols sortir.")]
    )
    submit = SubmitField("Confirmar la sortida")
