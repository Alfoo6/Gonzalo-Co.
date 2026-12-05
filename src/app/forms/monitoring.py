from flask_wtf import FlaskForm
from wtforms import HiddenField, SelectField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import InputRequired, Length


class StateForm(FlaskForm):
    state = SelectField(
        "Acció",
        choices=[SelectChoice("yes", "Sí"), SelectChoice("no", "No")],
        validators=[InputRequired()],
    )


class SimulationForm(FlaskForm):
    event_id = HiddenField(validators=[InputRequired(), Length(max=36)])
    mode = SelectField(
        "Simulació",
        choices=[SelectChoice("NORMAL", "Normal"), SelectChoice("OUTSIDE", "Fora de llindar")],
        validators=[InputRequired()],
    )
