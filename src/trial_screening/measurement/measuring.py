"""Compares a run with its expected answers: what it got right, and the conditions it breaks."""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

from trial_screening.assistant.recording import (
    Exchange,
    Recording,
    RecordingError,
    RecordingProblem,
    SecondExchange,
)
from trial_screening.domain import (
    Alert,
    Criterion,
    Evaluation,
    Evaluator,
    Outcome,
    Run,
    UnknownReason,
    UnprocessedReason,
    Value,
    Verification,
)
from trial_screening.measurement.alert_checks import (
    count_quotes,
    find_altered_alerts,
    find_wrong_alerts,
)
from trial_screening.measurement.answers import Answers, ExpectedAnswer
from trial_screening.measurement.checks import (
    Finding,
    PersonalData,
    find_altered_quotes,
    find_listed_data,
    find_listed_parts,
    find_visible_data,
    find_withdrawn,
)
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


class ValueMistake(StrEnum):
    """How the value of a criterion can be wrong. An unknown value is always the prudent one."""

    INVENTED = "invented"
    OMITTED = "omitted"
    MISREAD = "misread"
    UNPROCESSED = "unprocessed"


@dataclass(frozen=True)
class Check:
    """A condition, on how many cases it was checked, and where it breaks."""

    condition: Condition
    cases: int
    failures: tuple[Finding, ...]
    # What only a person can tell.
    doubts: tuple[Finding, ...] = ()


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
    # What was sent and answered about each note, with the tokens and the time of both rounds. The
    # keyword rule sends nothing.
    exchanges: tuple[Exchange, ...] = ()
    question_count: int = 0
    personal_data: PersonalData | None = None
    # The notes where something was hidden, and nothing was listed.
    unlisted: tuple[str, ...] = ()
    has_alerts: bool = False


type RecordedRun = tuple[Run, Recording | None]


class MeasurementProblem(StrEnum):
    """Why a run cannot be measured, or its report saved."""

    NOTES_CHANGED = "notes_changed"
    NO_ANSWERS_FOR_RUN = "no_answers_for_run"
    OFFICIAL_NOTES_REQUIRED = "official_notes_required"
    RUNS_NOT_COMPARABLE = "runs_not_comparable"
    INVALID_PERSONAL_DATA = "invalid_personal_data"
    PERSONAL_DATA_NOT_IN_NOTE = "personal_data_not_in_note"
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
    recording: Recording | None = None,
    personal_data: PersonalData | None = None,
    alerts: Sequence[Alert] = (),
) -> Measurement:
    """Compares a run with the answers, and checks it against the notes and what it left."""
    if compute_fingerprint(texts) != run.notes_fingerprint:
        raise MeasurementError(MeasurementProblem.NOTES_CHANGED)
    if answers.keys().isdisjoint(_count_note_ids(run)):
        raise MeasurementError(MeasurementProblem.NO_ANSWERS_FOR_RUN)
    recording = _select_exchanges(run, recording)
    comparisons = _compare(run, answers)
    checks = (
        _check_candidates_kept(comparisons),
        _check_literal_quotes(run, texts, alerts),
        _check_no_personal_data(run, recording, personal_data, alerts),
        _check_missing_hba1c(comparisons),
        _check_insulin_use(comparisons),
        _check_alerts(run, alerts),
    )
    asked_again = _find_second_exchanges(run, recording)
    exchanges = _add_costs(recording.exchanges if recording else (), asked_again)
    unlisted = tuple(
        each.note_id
        for each in exchanges
        if each.sent_text != texts[each.note_id] and each.note_id not in (personal_data or {})
    )
    return Measurement(
        run_id,
        run,
        comparisons,
        checks,
        exchanges,
        len(exchanges) + len(asked_again),
        personal_data,
        unlisted,
        bool(alerts),
    )


def require_comparable(main: Run, other: Run) -> None:
    """Raises unless the other is a run of the keyword rule on the same notes with the same code."""
    if not _have_same_conditions(main, other) or other.evaluator is not Evaluator.KEYWORD_RULE:
        raise MeasurementError(MeasurementProblem.RUNS_NOT_COMPARABLE)


def require_same_conditions(runs: Sequence[Run]) -> None:
    """Raises unless every run read the same notes with the same code."""
    if not all(_have_same_conditions(runs[0], other) for other in runs[1:]):
        raise MeasurementError(MeasurementProblem.RUNS_NOT_COMPARABLE)


def require_repetitions(main: RecordedRun, others: Sequence[RecordedRun]) -> None:
    """Raises unless each run asked the same model again, on the same notes in the same way."""
    run, _ = main
    # Two runs of the same answers always agree, and would prove nothing. Comparing the names of
    # their files would miss a copy, and the model never takes the same time twice.
    asked = {recording.exchanges for _, recording in (main, *others) if recording}
    if len(asked) <= len(others) or not all(
        _have_same_conditions(run, other)
        and (run.model, run.verification) == (other.model, other.verification)
        for other, _ in others
    ):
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


def count_value_errors(
    comparisons: Iterable[NoteComparison],
) -> Counter[tuple[Criterion, ValueMistake]]:
    """Counts the wrong values of each criterion by kind."""
    return Counter(
        (criterion, _classify_mistake(comparison, criterion))
        for comparison in comparisons
        for criterion in Criterion
        if not _has_right_value(comparison, criterion)
    )


def count_fully_correct(comparisons: Iterable[NoteComparison]) -> int:
    """Counts the notes with the right outcome and the seven right values."""
    return sum(not _has_error(comparison) for comparison in comparisons)


def count_unverified(run: Run) -> tuple[Counter[Criterion], int]:
    """Counts the criteria left unknown because a fact was not accepted, and their notes."""
    unverified = [
        (note.note_id, each.criterion)
        for note in run.evaluations
        for each in note.evaluation.criteria
        if each.unknown_reason is UnknownReason.UNVERIFIED
    ]
    note_ids = {note_id for note_id, _ in unverified}
    return Counter(criterion for _, criterion in unverified), len(note_ids)


def sort_errors(comparisons: Iterable[NoteComparison]) -> tuple[NoteComparison, ...]:
    """Returns the notes with something wrong, from the most to the least serious."""
    errors = [comparison for comparison in comparisons if _has_error(comparison)]
    return tuple(sorted(errors, key=lambda each: (SEVERITY[_pair_outcomes(each)], each.note_id)))


def find_only_correct(one: Measurement, other: Measurement) -> tuple[str, ...]:
    """Returns the notes whose outcome is right in the first run and wrong in the other."""
    return tuple(sorted(_find_correct(one) - _find_correct(other)))


def find_unstable(
    measurement: Measurement, repetitions: Iterable[Run]
) -> dict[str, tuple[Outcome | None, ...]]:
    """Returns the outcomes of each compared note that does not have the same one in every run."""
    runs = [_get_outcomes(run) for run in (measurement.run, *repetitions)]
    outcomes_by_note = {
        each.note_id: tuple(outcomes.get(each.note_id) for outcomes in runs)
        for each in sorted(measurement.comparisons, key=lambda each: each.note_id)
    }
    return {
        note_id: outcomes
        for note_id, outcomes in outcomes_by_note.items()
        if None in outcomes or len(set(outcomes)) > 1
    }


# From a run to its comparisons


def _have_same_conditions(one: Run, other: Run) -> bool:
    """Tells whether two runs read the same notes with the same code."""
    return (one.source_file, one.version, one.notes_fingerprint, _count_note_ids(one)) == (
        other.source_file,
        other.version,
        other.notes_fingerprint,
        _count_note_ids(other),
    )


def _get_outcomes(run: Run) -> dict[str, Outcome]:
    """Returns the outcome of each note that a run evaluated."""
    return {note.note_id: note.evaluation.outcome for note in run.evaluations}


def _select_exchanges(run: Run, recording: Recording | None) -> Recording | None:
    """Leaves only the notes of the run, or raises if what was sent about one is not there."""
    note_ids = _count_note_ids(run)
    exchanges = tuple(
        each for each in (recording.exchanges if recording else ()) if each.note_id in note_ids
    )
    recorded_ids = {each.note_id for each in exchanges}
    if run.evaluator is Evaluator.ASSISTANT and not recorded_ids.issuperset(_get_outcomes(run)):
        raise RecordingError(RecordingProblem.INCOMPLETE)
    if recording is None:
        return None
    second_round = recording.second_round and replace(
        recording.second_round,
        exchanges=tuple(
            each for each in recording.second_round.exchanges if each.note_id in note_ids
        ),
    )
    if run.verification is Verification.SECOND_ROUND and second_round is None:
        raise RecordingError(RecordingProblem.NO_SECOND_ROUND)
    return replace(recording, exchanges=exchanges, second_round=second_round)


def _find_second_exchanges(run: Run, recording: Recording | None) -> tuple[SecondExchange, ...]:
    """Returns what was asked again for this run. Another one may share its recording."""
    if recording is None or run.verification is not Verification.SECOND_ROUND:
        return ()
    return recording.second_round.exchanges


def _add_costs(
    exchanges: Iterable[Exchange], asked_again: Sequence[SecondExchange]
) -> tuple[Exchange, ...]:
    """Adds to each note the tokens and the time of what was asked again about it."""
    return tuple(
        replace(
            each,
            **{
                cost: getattr(each, cost)
                + sum(
                    getattr(other, cost) for other in asked_again if other.note_id == each.note_id
                )
                for cost in ("input_tokens", "output_tokens", "duration_ms")
            },
        )
        for each in exchanges
    )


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


def _classify_mistake(comparison: NoteComparison, criterion: Criterion) -> ValueMistake:
    """Returns the kind of a value that is wrong."""
    if comparison.obtained is None:
        return ValueMistake.UNPROCESSED
    if comparison.expected.values[criterion] is Value.UNKNOWN:
        return ValueMistake.INVENTED
    if _get_value(comparison, criterion) is Value.UNKNOWN:
        return ValueMistake.OMITTED
    return ValueMistake.MISREAD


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


def _check_no_personal_data(
    run: Run,
    recording: Recording | None,
    personal_data: PersonalData | None,
    alerts: Sequence[Alert],
) -> Check:
    """No text that the run left shows what a pattern sees, or what was listed."""
    listed = personal_data or {}
    failures = find_withdrawn(recording) + find_listed_data(run, recording, listed, alerts)
    doubts = find_visible_data(run, recording, alerts) + find_listed_parts(
        run, recording, listed, alerts
    )
    return Check(
        Condition.NO_PERSONAL_DATA,
        len(run.evaluations),
        failures,
        tuple(doubt for doubt in dict.fromkeys(doubts) if doubt not in failures),
    )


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
    if not run.is_for_doctors:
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
