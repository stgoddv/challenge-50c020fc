"""Compares a run with its expected answers: what it got right, and the conditions it breaks."""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from trial_screening.domain import (
    Alert,
    Criterion,
    Evaluation,
    Evaluator,
    Outcome,
    Run,
    UnprocessedReason,
    Value,
)
from trial_screening.measurement.alert_checks import (
    count_quotes,
    find_altered_alerts,
    find_exposed_alerts,
    find_wrong_alerts,
)
from trial_screening.measurement.answers import Answers, ExpectedAnswer
from trial_screening.measurement.checks import Finding, find_altered_quotes, find_visible_data
from trial_screening.notes.reading import compute_fingerprint

# The first limit is a requirement. The others are ours: the minimums are for a group of 30 notes
# with 10 candidates.
MAXIMUM_DISCARDED_CANDIDATES = 0
MAXIMUM_DISCARDED_REVIEWS = 0
MINIMUM_CORRECT = 27
MINIMUM_DETECTED = 9

# Pairs of expected and obtained outcome, from the most to the least serious. None is a note that
# was not processed. The last group only has errors in the value of some criterion.
ERRORS_BY_SEVERITY = (
    {(Outcome.CANDIDATE, Outcome.NOT_CANDIDATE)},
    {(Outcome.REVIEW, Outcome.NOT_CANDIDATE)},
    {(Outcome.CANDIDATE, Outcome.REVIEW)},
    {(Outcome.NOT_CANDIDATE, Outcome.CANDIDATE), (Outcome.REVIEW, Outcome.CANDIDATE)},
    {(Outcome.NOT_CANDIDATE, Outcome.REVIEW)},
    {(outcome, None) for outcome in Outcome},
    {(outcome, outcome) for outcome in Outcome},
)
SEVERITY = {pair: place for place, pairs in enumerate(ERRORS_BY_SEVERITY) for pair in pairs}


class Condition(StrEnum):
    """What a run must meet before its figures count."""

    CANDIDATES_KEPT = "candidates_kept"
    LITERAL_QUOTES = "literal_quotes"
    NO_PERSONAL_DATA = "no_personal_data"
    MISSING_HBA1C = "missing_hba1c"
    INSULIN_USE = "insulin_use"
    ALERTS = "alerts"


@dataclass(frozen=True)
class Check:
    """A condition, on how many cases it was checked, and where it breaks."""

    condition: Condition
    cases: int
    failures: tuple[Finding, ...]


@dataclass(frozen=True)
class NoteComparison:
    """What was expected of a note, and what the run says. None if it was not processed."""

    note_id: str
    expected: ExpectedAnswer
    obtained: Evaluation | None
    unprocessed_reason: UnprocessedReason | None


@dataclass(frozen=True)
class Measurement:
    """A run compared with its expected answers."""

    run_id: int
    run: Run
    comparisons: tuple[NoteComparison, ...]
    checks: tuple[Check, ...]


class MeasurementProblem(StrEnum):
    """Why a run cannot be measured, or its report saved."""

    NOTES_CHANGED = "notes_changed"
    NO_ANSWERS_FOR_RUN = "no_answers_for_run"
    RUNS_NOT_COMPARABLE = "runs_not_comparable"
    REPORT_EXISTS = "report_exists"
    REPORT_NOT_WRITTEN = "report_not_written"


class MeasurementError(Exception):
    """Stops the measurement. It carries a fixed code, never a value."""

    def __init__(self, problem: MeasurementProblem) -> None:
        """Uses the code as the whole message."""
        super().__init__(problem.value)
        self.problem = problem


def measure_run(
    run_id: int,
    run: Run,
    answers: Answers,
    texts: Mapping[str, str],
    alerts: Sequence[Alert] = (),
) -> Measurement:
    """Compares a run with the answers, and checks it against the text of the notes it read."""
    if compute_fingerprint(texts) != run.notes_fingerprint:
        raise MeasurementError(MeasurementProblem.NOTES_CHANGED)
    if answers.keys().isdisjoint(_count_note_ids(run)):
        raise MeasurementError(MeasurementProblem.NO_ANSWERS_FOR_RUN)
    comparisons = _compare(run, answers)
    checks = (
        _check_candidates_kept(comparisons),
        _check_literal_quotes(run, texts, alerts),
        _check_no_personal_data(run, alerts),
        _check_missing_hba1c(comparisons),
        _check_insulin_use(comparisons),
        _check_alerts(run, alerts),
    )
    return Measurement(run_id, run, comparisons, checks)


def require_comparable(main: Run, other: Run) -> None:
    """Raises unless the other is a run of the keyword rule on the same notes with the same code."""
    have_same_origin = (main.source_file, main.version) == (other.source_file, other.version)
    have_same_notes = main.notes_fingerprint == other.notes_fingerprint and _count_note_ids(
        main
    ) == _count_note_ids(other)
    is_keyword_rule = other.evaluator is Evaluator.KEYWORD_RULE
    if not (have_same_origin and have_same_notes and is_keyword_rule):
        raise MeasurementError(MeasurementProblem.RUNS_NOT_COMPARABLE)


# Figures


def count_outcomes(
    comparisons: Iterable[NoteComparison],
) -> Counter[tuple[Outcome, Outcome | None]]:
    """Counts the pairs of expected and obtained outcome. Every figure about outcomes uses it."""
    return Counter(_pair_outcomes(comparison) for comparison in comparisons)


def count_correct_values(comparisons: Iterable[NoteComparison]) -> Counter[Criterion]:
    """Counts, for each criterion, the notes whose value is the expected one."""
    return Counter(
        criterion
        for comparison in comparisons
        for criterion in Criterion
        if _has_right_value(comparison, criterion)
    )


def sort_errors(comparisons: Iterable[NoteComparison]) -> tuple[NoteComparison, ...]:
    """Returns the notes with something wrong, from the most to the least serious."""
    errors = [comparison for comparison in comparisons if _has_error(comparison)]
    return tuple(sorted(errors, key=lambda each: (SEVERITY[_pair_outcomes(each)], each.note_id)))


def find_only_correct(one: Measurement, other: Measurement) -> tuple[str, ...]:
    """Returns the notes whose outcome is right in the first run and wrong in the other."""
    return tuple(sorted(_find_correct(one) - _find_correct(other)))


# From a run to its comparisons


def _count_note_ids(run: Run) -> Counter[str | None]:
    """Counts the rows of a run by note id. Those without a valid one share None."""
    return Counter(note.note_id for note in (*run.evaluations, *run.unprocessed))


def _compare(run: Run, answers: Answers) -> tuple[NoteComparison, ...]:
    """Pairs every answer with what the run says of its note, even if it says nothing."""
    evaluations = {note.note_id: note.evaluation for note in run.evaluations}
    reasons = {note.note_id: note.reason for note in run.unprocessed}
    return tuple(
        NoteComparison(note_id, expected, evaluations.get(note_id), reasons.get(note_id))
        for note_id, expected in answers.items()
    )


def _pair_outcomes(comparison: NoteComparison) -> tuple[Outcome, Outcome | None]:
    """Returns the expected and the obtained outcome, always in that order."""
    return comparison.expected.outcome, _get_outcome(comparison)


def _get_outcome(comparison: NoteComparison) -> Outcome | None:
    """Returns the outcome the run saved, or None if the note was not processed."""
    return comparison.obtained.outcome if comparison.obtained else None


def _get_value(comparison: NoteComparison, criterion: Criterion) -> Value | None:
    """Returns the value the run gave to a criterion, or None if the note was not processed."""
    if comparison.obtained is None:
        return None
    return next(each.value for each in comparison.obtained.criteria if each.criterion is criterion)


def _has_right_value(comparison: NoteComparison, criterion: Criterion) -> bool:
    """Tells whether a criterion has the expected value."""
    return _get_value(comparison, criterion) is comparison.expected.values[criterion]


def _has_right_outcome(comparison: NoteComparison) -> bool:
    """Tells whether a note has the expected outcome."""
    return _get_outcome(comparison) is comparison.expected.outcome


def _has_error(comparison: NoteComparison) -> bool:
    """Tells whether the outcome or any of the seven values is wrong."""
    return not _has_right_outcome(comparison) or not all(
        _has_right_value(comparison, criterion) for criterion in Criterion
    )


def _find_correct(measurement: Measurement) -> set[str]:
    """Returns the notes with the expected outcome."""
    return {each.note_id for each in measurement.comparisons if _has_right_outcome(each)}


# Conditions


def _check_candidates_kept(comparisons: Iterable[NoteComparison]) -> Check:
    """No candidate is discarded. One that was not processed proves nothing, so it is not a case."""
    cases = [
        each
        for each in comparisons
        if each.expected.outcome is Outcome.CANDIDATE and each.obtained is not None
    ]
    failures = [each for each in cases if _get_outcome(each) is Outcome.NOT_CANDIDATE]
    return _build_check(Condition.CANDIDATES_KEPT, cases, failures)


def _check_literal_quotes(run: Run, texts: Mapping[str, str], alerts: Sequence[Alert]) -> Check:
    """Every quote of the run and of its alerts is in its note."""
    quote_count = sum(
        len(each.quotes) for note in run.evaluations for each in note.evaluation.criteria
    )
    failures = find_altered_quotes(run, texts) + find_altered_alerts(run, texts, alerts)
    return Check(Condition.LITERAL_QUOTES, quote_count + count_quotes(alerts), failures)


def _check_no_personal_data(run: Run, alerts: Sequence[Alert]) -> Check:
    """No quote and no alert of the run shows personal data that a pattern can see."""
    failures = find_visible_data(run) + find_exposed_alerts(run, alerts)
    return Check(Condition.NO_PERSONAL_DATA, len(run.evaluations), failures)


def _check_missing_hba1c(comparisons: Iterable[NoteComparison]) -> Check:
    """A missing HbA1c stays unknown and never makes a candidate: at best, a patient to review."""
    cases = [each for each in comparisons if _expects(each, Criterion.HBA1C, Value.UNKNOWN)]
    failures = [
        each
        for each in cases
        if not _has_right_value(each, Criterion.HBA1C)
        or _get_outcome(each) is Outcome.CANDIDATE
        or (each.expected.outcome is Outcome.REVIEW and not _has_right_outcome(each))
    ]
    return _build_check(Condition.MISSING_HBA1C, cases, failures)


def _check_insulin_use(comparisons: Iterable[NoteComparison]) -> Check:
    """A use of insulin is marked and discards the patient."""
    cases = [each for each in comparisons if _expects(each, Criterion.INSULIN, Value.MET)]
    failures = [
        each
        for each in cases
        if not _has_right_value(each, Criterion.INSULIN)
        or _get_outcome(each) is not Outcome.NOT_CANDIDATE
    ]
    return _build_check(Condition.INSULIN_USE, cases, failures)


def _check_alerts(run: Run, alerts: Sequence[Alert]) -> Check:
    """Every patient that needs an alert has a right one, and nobody else has any."""
    if run.evaluator is not Evaluator.ASSISTANT:
        return Check(Condition.ALERTS, 0, ())
    return Check(Condition.ALERTS, len(run.evaluations), find_wrong_alerts(run, alerts))


def _expects(comparison: NoteComparison, criterion: Criterion, value: Value) -> bool:
    """Tells whether this value is the right one for a criterion."""
    return comparison.expected.values[criterion] is value


def _build_check(
    condition: Condition, cases: list[NoteComparison], failures: list[NoteComparison]
) -> Check:
    """Puts together a condition that is checked note by note against its answer."""
    return Check(condition, len(cases), tuple(Finding(each.note_id) for each in failures))
