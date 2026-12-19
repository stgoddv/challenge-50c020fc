"""Writes the alert for the doctor from a saved result, with a fixed template and no model."""

from collections.abc import Set

from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    MissingPart,
    NotApplicableReason,
    NoteEvaluation,
    UnknownReason,
    Value,
)
from trial_screening.study.wording import CRITERION_NAMES, EXCLUSIONS, MISSING_PART_NAMES

MAXIMUM_WORDS = 60

MET_INCLUSIONS = "Se cumple"
ABSENT_EXCLUSIONS = "Exclusiones que no se dan"
PENDING_HEADINGS = {
    UnknownReason.DOUBTFUL: "Confirmar, es dudoso",
    UnknownReason.UNVERIFIED: "Confirmar, no se pudo verificar",
    UnknownReason.INCOMPLETE: "Falta en la nota",
    UnknownReason.MISSING: "Falta en la nota",
}
# In the order they are read: what the doctor has to do goes first.
HEADINGS = tuple(dict.fromkeys((*PENDING_HEADINGS.values(), MET_INCLUSIONS, ABSENT_EXCLUSIONS)))

SHORT_NOT_APPLICABLE_REASONS = {
    NotApplicableReason.MALE: "hombre",
    NotApplicableReason.OVER_AGE_LIMIT: "edad",
}


def write_alert(note: NoteEvaluation) -> str:
    """Returns the alert. If it is too long, the longest quotes are left for the detail."""
    quoted = [each for each in note.evaluation.criteria if each.quotes]
    quoted.sort(key=_count_quoted_words)
    alert = _fill_template(note, hidden=set())
    hidden = set()
    while len(alert.split()) > MAXIMUM_WORDS and quoted:
        hidden.add(quoted.pop().criterion)
        alert = _fill_template(note, hidden)
    return alert


def _count_quoted_words(evaluation: CriterionEvaluation) -> int:
    """Adds the words of every quote of a criterion, because they are shown or hidden together."""
    return sum(len(quote.fragment.split()) for quote in evaluation.quotes)


def _fill_template(note: NoteEvaluation, hidden: Set[Criterion]) -> str:
    """Returns the whole text, with the name of a criterion where its quotes are hidden."""
    items = {heading: [] for heading in HEADINGS}
    for evaluation in note.evaluation.criteria:
        quotes = "" if evaluation.criterion in hidden else _join_quotes(evaluation)
        items[_choose_heading(evaluation)].append(_write_item(evaluation, quotes))
    sentences = [
        f"{note.patient_id} podría calificar para el estudio EST-01.",
        *(f"{heading}: {', '.join(group)}." for heading, group in items.items() if group),
        *(["Ver detalle."] if hidden else []),
        "La decisión es suya.",
    ]
    return " ".join(sentences)


def _join_quotes(evaluation: CriterionEvaluation) -> str:
    """Returns the short quotes of a criterion, each one exactly as it is in the note."""
    return ", ".join(f"«{quote.fragment}»" for quote in evaluation.quotes)


def _choose_heading(evaluation: CriterionEvaluation) -> str:
    """Returns the part of the alert where a criterion goes. One that excludes has none."""
    if evaluation.unknown_reason:
        return PENDING_HEADINGS[evaluation.unknown_reason]
    is_exclusion = evaluation.criterion in EXCLUSIONS
    if is_exclusion and evaluation.value is not Value.MET:
        return ABSENT_EXCLUSIONS
    if not is_exclusion and evaluation.value is Value.MET:
        return MET_INCLUSIONS
    raise ValueError(f"{evaluation.criterion}: it excludes the patient, who needs no alert")


def _write_item(evaluation: CriterionEvaluation, quotes: str) -> str:
    """Returns what the alert says of a criterion: its quotes, its name or both."""
    name = _name_inside_sentence(evaluation)
    if evaluation.not_applicable_reason:
        reason = SHORT_NOT_APPLICABLE_REASONS[evaluation.not_applicable_reason]
        return f"{name} (no aplica: {reason})"
    if not quotes:
        return name
    if evaluation.unknown_reason or not _explains_itself(evaluation):
        return f"{name} ({quotes})"
    return quotes


def _explains_itself(evaluation: CriterionEvaluation) -> bool:
    """Tells whether the quote says by itself which criterion it answers."""
    if len(evaluation.quotes) > 1:
        # The second one is usually a date, which alone could belong to anything.
        return False
    # A list of medications answers about insulin without naming it.
    is_insulin = evaluation.criterion is Criterion.INSULIN
    return not is_insulin or "insulina" in evaluation.quotes[0].fragment.lower()


def _name_inside_sentence(evaluation: CriterionEvaluation) -> str:
    """Returns the name of a criterion or, if it is incomplete, of the part it needs."""
    criterion = evaluation.criterion
    name = CRITERION_NAMES[criterion]
    if criterion is not Criterion.HBA1C:
        name = name.lower()
    if evaluation.missing_part is None:
        return name
    missing_part = MISSING_PART_NAMES[evaluation.missing_part]
    if evaluation.missing_part is MissingPart.EXACT_DATE:
        # The other parts already say what they belong to.
        return f"{missing_part} de {name}"
    return missing_part
