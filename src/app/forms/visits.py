from flask_wtf import FlaskForm
from wtforms import RadioField, TextAreaField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import InputRequired, Length, Optional, ValidationError

from ..interfaces.visits import VISIT_MODALITIES, VISIT_REASONS, VisitRequestData, VisitResponseData
from ..services.errors import InvalidData
from ..time_utils import visit_instant
from .medical import VisitField


class VisitChoiceField(RadioField):
    def pre_validate(self, form):
        if self.data not in {choice.value for choice in self.choices}:
            raise ValidationError("Tria una de les opcions.")


class VisitRequestForm(FlaskForm):
    reason = VisitChoiceField(
        "De què vols parlar?",
        choices=[SelectChoice(k, v[0]) for k, v in VISIT_REASONS.items()],
        validators=[InputRequired(message="Tria el motiu de la visita.")],
    )
    modality = VisitChoiceField(
        "Com prefereixes la visita?",
        choices=[SelectChoice(k, v) for k, v in VISIT_MODALITIES.items()],
        validators=[InputRequired(message="Tria la modalitat que prefereixes.")],
    )
    note = TextAreaField(
        "Vols explicar alguna cosa més? (opcional)",
        validators=[Optional(), Length(max=2000, message="Escriu com a màxim 2000 caràcters.")],
    )

    def request_data(self):
        return VisitRequestData(self.reason.data, self.modality.data, self.note.data)


class VisitScheduleForm(FlaskForm):
    scheduled_at = VisitField(
        "Data i hora de la visita",
        format="%Y-%m-%dT%H:%M",
        validators=[InputRequired(message="Tria una data i hora.")],
    )
    response_note = TextAreaField(
        "Resposta al pacient (opcional)",
        validators=[Optional(), Length(max=2000, message="Escriu com a màxim 2000 caràcters.")],
    )

    def response_data(self):
        try:
            at = visit_instant(self.scheduled_at.data)
        except ValueError as error:
            raise InvalidData({"scheduled_at": str(error)}) from error
        return VisitResponseData(at, self.response_note.data)
