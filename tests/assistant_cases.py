"""Four invented notes, and an invented model that answers about them."""

import json
from dataclasses import fields

from trial_screening.assistant.extraction import Extraction
from trial_screening.assistant.ollama import ModelAnswer, ModelError

PERSONAL_DATA = "Rosa Soto"
MODEL_NAME = "invented:1b@0123456789ab"

CANDIDATE_TEXT = (
    "Paciente de 58 años. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. HbA1c 8,4 %. "
    "VFG estimada 72 mL/min. No usa insulina. No participa en otros estudios clínicos."
)
INSULIN_TEXT = f"La paciente Sra. {PERSONAL_DATA} usa insulina NPH."
BLOCKED_TEXT = "Glicemia +56 mg/dL."
UNANSWERED_TEXT = "Control sin novedades."

NOT_FOUND = {"fragment": "", "status": "not_found", "value": ""}


def find(fragment, value):
    """A fact that the model says it found."""
    return {"fragment": fragment, "status": "found", "value": value}


def answer_with(**facts):
    """An answer of the model with these facts, and without the others."""
    content = {each.name: NOT_FOUND for each in fields(Extraction)} | facts
    return json.dumps(content, ensure_ascii=False)


CANDIDATE_ANSWER = answer_with(
    age=find("58 años", "58 años"),
    diabetes_type=find("Diabetes mellitus tipo 2", "type_2"),
    diagnosis_date=find("diagnosticada en marzo de 2020", "marzo de 2020"),
    hba1c=find("HbA1c 8,4 %", "8,4 %"),
    renal=find("VFG estimada 72 mL/min", "72 mL/min"),
    insulin=find("No usa insulina", "does_not_use"),
    other_study=find("No participa en otros estudios clínicos", "none"),
)
INSULIN_ANSWER = answer_with(insulin=find("usa insulina NPH", "uses"))


class InventedModel:
    """Answers according to a phrase of the note, and fails if it knows none. Keeps what it got."""

    def __init__(self, answers=None):
        self.answers = answers or {"58 años": CANDIDATE_ANSWER, "insulina NPH": INSULIN_ANSWER}
        self.received = []

    def __call__(self, text):
        self.received.append(text.text)
        for phrase, answer in self.answers.items():
            if phrase in text.text:
                return ModelAnswer(answer, 1000, 400)
        raise ModelError
