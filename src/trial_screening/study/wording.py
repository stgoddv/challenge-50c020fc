"""The Spanish words of the study, and what each one means in the code."""

from trial_screening.domain import Criterion, Outcome, Value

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
