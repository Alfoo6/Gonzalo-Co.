import re

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateTimeLocalField,
    FloatField,
    SelectField,
    StringField,
    TextAreaField,
)
from wtforms.fields.choices import SelectChoice
from wtforms.validators import InputRequired, Length, Optional, ValidationError

from ..interfaces.medical import PrescriptionData, RecordData, ReviewData, ThresholdData
from ..services.errors import InvalidData
from ..time_utils import visit_instant


class VisitField(DateTimeLocalField):
    def process_formdata(self, values):
        try:
            super().process_formdata(values)
        except ValueError:
            raise ValueError("Escriu una data i hora vàlides.") from None


class NumberField(FloatField):
    def process_formdata(self, values):
        try:
            super().process_formdata(values)
        except ValueError:
            raise ValueError("Escriu un nombre vàlid.") from None


class RiskField(SelectField):
    def pre_validate(self, form):
        if self.data not in {"LOW", "MEDIUM", "HIGH"}:
            raise ValidationError("Tria un nivell de risc vàlid.")


class RecordForm(FlaskForm):
    diseases = TextAreaField(
        "Malalties", validators=[Optional(), Length(max=10000, message="Màxim 10000 caràcters.")]
    )
    no_known_diseases = BooleanField("Sense malalties conegudes")
    symptoms = TextAreaField(
        "Símptomes", validators=[Optional(), Length(max=10000, message="Màxim 10000 caràcters.")]
    )
    notes = TextAreaField(
        "Observacions", validators=[Optional(), Length(max=10000, message="Màxim 10000 caràcters.")]
    )
    declared_medication = TextAreaField(
        "Medicació que prens actualment",
        validators=[Optional(), Length(max=10000, message="Màxim 10000 caràcters.")],
    )
    no_medication = BooleanField("Sense medicació")
    planned_visit_at = VisitField(
        "Data i hora de la visita", format="%Y-%m-%dT%H:%M", validators=[Optional()]
    )

    def record_data(self):
        try:
            at = visit_instant(self.planned_visit_at.data)
        except ValueError as error:
            raise InvalidData({"planned_visit_at": str(error)}) from error
        return RecordData(
            self.diseases.data,
            self.no_known_diseases.data,
            self.symptoms.data,
            self.notes.data,
            self.declared_medication.data,
            self.no_medication.data,
            at,
        )


class SubmitForm(FlaskForm):
    confirmed = BooleanField("He revisat el resum i vull enviar-lo al meu metge")


class ReviewForm(RecordForm):
    data_reviewed = BooleanField("Confirmo que he revisat les dades mèdiques")
    medication_reviewed = BooleanField(
        "Confirmo la revisió de la medicació i del tractament proposat"
    )
    no_treatment = BooleanField("Confirmo explícitament que no cal tractament")

    def review_data(self, planned_visit_at):
        from dataclasses import replace

        return ReviewData(
            replace(self.record_data(), planned_visit_at=planned_visit_at),
            self.data_reviewed.data,
            self.medication_reviewed.data,
            self.no_treatment.data,
        )


class TestsForm(FlaskForm):
    tests_request = TextAreaField("Motiu i proves o informació que se sol·liciten")


class ResultsForm(FlaskForm):
    tests_results = TextAreaField("Resultats i informació rebuda")
    visit_at = VisitField(
        "Nova visita (opcional)", format="%Y-%m-%dT%H:%M", validators=[Optional()]
    )

    def visit_instant(self):
        try:
            return visit_instant(self.visit_at.data)
        except ValueError as error:
            raise InvalidData({"visit_at": str(error)}) from error


class PrescriptionForm(FlaskForm):
    name = StringField("Nom fictici del medicament")
    dose = NumberField(
        "Dosi",
        validators=[InputRequired(message="Indica una dosi numèrica.")],
        render_kw={"step": "any"},
    )
    dose_unit = StringField("Unitat de la dosi")
    hours = StringField("Horaris diaris")

    def prescription_data(self):
        hours = [h.strip() for h in (self.hours.data or "").split(",")]
        if any(not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", h) for h in hours):
            raise InvalidData(
                {"hours": "Escriu hores HH:MM separades per comes, per exemple 08:00, 20:00."}
            )
        return PrescriptionData(
            self.name.data,
            self.dose.data,
            self.dose_unit.data,
            tuple(int(h[:2]) * 60 + int(h[3:]) for h in hours),
        )


class ThresholdForm(FlaskForm):
    minimum = NumberField(
        "Mínim (bpm)",
        validators=[InputRequired(message="Indica el mínim numèric.")],
        render_kw={"step": "any"},
    )
    maximum = NumberField(
        "Màxim (bpm)",
        validators=[InputRequired(message="Indica el màxim numèric.")],
        render_kw={"step": "any"},
    )
    risk = RiskField(
        "Risc",
        choices=[
            SelectChoice("LOW", "Baix"),
            SelectChoice("MEDIUM", "Mitjà"),
            SelectChoice("HIGH", "Alt"),
        ],
        validate_choice=True,
    )

    def threshold_data(self):
        return ThresholdData(self.minimum.data, self.maximum.data, self.risk.data)
