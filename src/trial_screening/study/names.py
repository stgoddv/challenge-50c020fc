"""The names that each criterion has in a note, to instruct the model and to verify its answer."""

from collections.abc import Mapping

from trial_screening.domain import Criterion

# Each one is in the criteria of the study or in the notes without an official answer, except
# "insulinoterapia": one of our own cases showed a use that did not exclude.
MENTION_NAMES: Mapping[Criterion, tuple[str, ...]] = {
    Criterion.AGE: ("paciente",),
    Criterion.DIAGNOSIS: ("diabetes",),
    Criterion.HBA1C: ("HbA1c", "hemoglobina glicosilada"),
    Criterion.PREGNANCY: ("embarazo",),
    Criterion.RENAL: ("VFG", "velocidad de filtración glomerular", "insuficiencia renal grave"),
    Criterion.INSULIN: ("insulina", "insulinoterapia"),
    Criterion.OTHER_STUDY: ("participa", "participó"),
}
