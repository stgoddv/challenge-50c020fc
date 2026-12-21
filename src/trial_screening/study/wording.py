"""The words in Spanish: those of the official files, and those that the reader sees."""

from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    DoctorResponse,
    Evaluator,
    MissingPart,
    NotApplicableReason,
    Outcome,
    UnknownReason,
    UnprocessedReason,
    Value,
    Verification,
)

# The words of the official files

CRITERION_BY_WORD = {
    "edad": Criterion.AGE,
    "diagnostico": Criterion.DIAGNOSIS,
    "hba1c": Criterion.HBA1C,
    "embarazo": Criterion.PREGNANCY,
    "renal": Criterion.RENAL,
    "insulina": Criterion.INSULIN,
    "otro_estudio": Criterion.OTHER_STUDY,
}
VALUE_BY_WORD = {
    "cumple": Value.MET,
    "no_cumple": Value.NOT_MET,
    "sin_info": Value.UNKNOWN,
    "no_aplica": Value.NOT_APPLICABLE,
}
OUTCOME_BY_WORD = {
    "candidato": Outcome.CANDIDATE,
    "no_candidato": Outcome.NOT_CANDIDATE,
    "revisar": Outcome.REVIEW,
}

# The words for the reader

EVALUATOR_NAMES = {Evaluator.ASSISTANT: "asistente", Evaluator.KEYWORD_RULE: "regla simple"}
VERIFICATION_NAMES = {
    Verification.NONE: "sin confirmar",
    Verification.CODE: "confirma el código",
    Verification.SECOND_ROUND: "segunda ronda",
}
CRITERION_NAMES = {
    Criterion.AGE: "Edad",
    Criterion.DIAGNOSIS: "Diagnóstico",
    Criterion.HBA1C: "HbA1c",
    Criterion.PREGNANCY: "Embarazo",
    Criterion.RENAL: "Función renal",
    Criterion.INSULIN: "Uso de insulina",
    Criterion.OTHER_STUDY: "Participación en otro estudio",
}
EXCLUSIONS = {Criterion.PREGNANCY, Criterion.RENAL, Criterion.INSULIN, Criterion.OTHER_STUDY}
VALUE_NAMES = {
    Value.MET: "cumple",
    Value.NOT_MET: "no cumple",
    Value.UNKNOWN: "sin información",
    Value.NOT_APPLICABLE: "no aplica",
}
OUTCOME_NAMES = {
    Outcome.CANDIDATE: "posible candidato",
    Outcome.NOT_CANDIDATE: "no candidato",
    Outcome.REVIEW: "revisar",
}
UNKNOWN_REASON_NAMES = {
    UnknownReason.MISSING: "No está en la nota",
    UnknownReason.DOUBTFUL: "Dudoso",
    UnknownReason.INCOMPLETE: "Incompleto",
    UnknownReason.UNVERIFIED: "No se pudo verificar",
}
MISSING_PART_NAMES = {
    MissingPart.EXACT_DATE: "la fecha precisa",
    MissingPart.DIABETES_TYPE: "el tipo de diabetes",
    MissingPart.DIAGNOSIS_DATE: "la fecha del diagnóstico",
    MissingPart.STUDY_DATE: "la fecha del otro estudio",
}
NOT_APPLICABLE_REASON_NAMES = {
    NotApplicableReason.MALE: "Es hombre",
    NotApplicableReason.OVER_AGE_LIMIT: "Tiene más de 50 años",
}
UNPROCESSED_REASON_NAMES = {
    UnprocessedReason.MALFORMED_ROW: "fila mal formada",
    UnprocessedReason.POSSIBLE_PERSONAL_DATA: "posible dato personal",
    UnprocessedReason.INTERNAL_ERROR: "error interno",
    UnprocessedReason.NO_MODEL_ANSWER: "el modelo no respondió",
    UnprocessedReason.INVALID_MODEL_ANSWER: "la respuesta del modelo no tiene la forma pedida",
}
DOCTOR_RESPONSE_NAMES = {
    DoctorResponse.SEEN: "visto",
    DoctorResponse.ACCEPTED: "aceptó evaluar",
    DoctorResponse.DISMISSED: "descartó",
}


def name_evaluator(evaluator: Evaluator, verification: Verification | None) -> str:
    """Returns who obtained the facts, and how they were confirmed if it is not the usual way."""
    name = EVALUATOR_NAMES[evaluator]
    if verification in (None, Verification.CODE):
        return name
    return f"{name}, {VERIFICATION_NAMES[verification]}"


def name_criterion(criterion: Criterion) -> str:
    """Returns the name of a criterion, and whether it excludes."""
    name = CRITERION_NAMES[criterion]
    return f"{name} (exclusión)" if criterion in EXCLUSIONS else name


def explain_no_answer(evaluation: CriterionEvaluation) -> str:
    """Returns why a criterion is unknown or does not apply, or nothing if it has an answer."""
    if evaluation.not_applicable_reason:
        return NOT_APPLICABLE_REASON_NAMES[evaluation.not_applicable_reason]
    if evaluation.missing_part:
        missing_part = MISSING_PART_NAMES[evaluation.missing_part]
        return f"{UNKNOWN_REASON_NAMES[UnknownReason.INCOMPLETE]}, falta {missing_part}"
    if evaluation.unknown_reason:
        return UNKNOWN_REASON_NAMES[evaluation.unknown_reason]
    return ""
