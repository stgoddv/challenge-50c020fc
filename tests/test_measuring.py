"""Checks every figure of a measurement against counts made by hand, and known systems."""

from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from measurement_cases import (
    ANSWERS,
    CANDIDATE,
    EVALUATIONS,
    MET,
    NOT_CANDIDATE,
    OTHER_RUN,
    REVIEW,
    RUN,
    RUN_WITHOUT_ITS_ID,
    TEXTS,
    UNKNOWN,
    build_run,
    expect,
    measure,
    obtain,
    write_texts,
)
from trial_screening.domain import (
    Criterion,
    Outcome,
    UnprocessedNote,
    UnprocessedReason,
    Value,
)
from trial_screening.measurement.answers import read_csv_answers
from trial_screening.measurement.checks import Finding
from trial_screening.measurement.measuring import (
    Check,
    Condition,
    MeasurementError,
    MeasurementProblem,
    ValueMistake,
    count_correct_values,
    count_fully_correct,
    count_outcomes,
    count_value_errors,
    find_only_correct,
    measure_run,
    require_comparable,
    sort_errors,
)
from trial_screening.notes.reading import compute_fingerprint

UNLABELED_ANSWERS = Path(__file__).parent.parent / "data" / "expected" / "unlabeled-notes.csv"


def get_check(measurement, condition):
    return next(check for check in measurement.checks if check.condition is condition)


def count_correct(measurement):
    counts = count_outcomes(measurement.comparisons)
    return sum(counts[outcome, outcome] for outcome in Outcome)


def list_errors(measurement):
    return [comparison.note_id for comparison in sort_errors(measurement.comparisons)]


# The ten notes counted by hand. The one that was not processed is there in its two forms.

ten_notes = pytest.mark.parametrize(
    "run", [RUN, RUN_WITHOUT_ITS_ID], ids=["unprocessed", "without its id"]
)


@ten_notes
def test_the_table_has_what_was_expected_in_its_rows(run):
    counts = count_outcomes(measure(run, ANSWERS).comparisons)
    obtained = (CANDIDATE, NOT_CANDIDATE, REVIEW, None)
    assert {row: [counts[row, column] for column in obtained] for row in Outcome} == {
        CANDIDATE: [1, 1, 1, 0],
        NOT_CANDIDATE: [1, 2, 1, 1],
        REVIEW: [0, 1, 1, 0],
    }
    assert counts.total() == 10


@ten_notes
def test_the_main_figure_counts_the_right_outcomes(run):
    assert count_correct(measure(run, ANSWERS)) == 4


@ten_notes
def test_the_right_values_are_counted_by_criterion(run):
    assert count_correct_values(measure(run, ANSWERS).comparisons) == {
        Criterion.AGE: 9,
        Criterion.DIAGNOSIS: 8,
        Criterion.HBA1C: 8,
        Criterion.PREGNANCY: 9,
        Criterion.RENAL: 8,
        Criterion.INSULIN: 6,
        Criterion.OTHER_STUDY: 9,
    }


@ten_notes
def test_the_conditions_say_on_how_many_cases_and_where_they_fail(run):
    assert measure(run, ANSWERS).checks == (
        Check(Condition.CANDIDATES_KEPT, 3, (Finding("NOTA-103"),)),
        # Nine notes with seven criteria, less the four that are unknown.
        Check(Condition.LITERAL_QUOTES, 59, ()),
        Check(Condition.NO_PERSONAL_DATA, 9, ()),
        Check(Condition.MISSING_HBA1C, 1, ()),
        Check(Condition.INSULIN_USE, 2, (Finding("NOTA-109"),)),
        # A run of the keyword rule alerts nobody.
        Check(Condition.ALERTS, 0, ()),
    )


@ten_notes
def test_the_errors_go_from_the_most_to_the_least_serious(run):
    assert list_errors(measure(run, ANSWERS)) == [
        "NOTA-103",
        "NOTA-106",
        "NOTA-102",
        "NOTA-105",
        "NOTA-109",
        "NOTA-108",
        "NOTA-110",
    ]


def test_the_notes_that_only_one_run_gets_right_are_told_apart():
    assert find_only_correct(measure(RUN, ANSWERS), measure(OTHER_RUN, ANSWERS)) == ("NOTA-101",)
    assert find_only_correct(measure(OTHER_RUN, ANSWERS), measure(RUN, ANSWERS)) == (
        "NOTA-102",
        "NOTA-108",
    )


def test_a_comparison_keeps_why_its_note_was_not_processed():
    comparisons = {each.note_id: each for each in measure(RUN, ANSWERS).comparisons}
    assert comparisons["NOTA-108"].obtained is None
    assert comparisons["NOTA-108"].unprocessed_reason is UnprocessedReason.POSSIBLE_PERSONAL_DATA
    assert comparisons["NOTA-101"].unprocessed_reason is None


# Systems whose figures are known without running anything.


@pytest.fixture(scope="module")
def unlabeled():
    """Our answers for the 30 notes without an official one."""
    return read_csv_answers(UNLABELED_ANSWERS)


def answer_always(outcome, answers):
    """A system that says the same of every patient."""
    return build_run(*(obtain(note_id, outcome) for note_id in answers))


def test_a_perfect_system_has_no_errors(unlabeled):
    run = build_run(
        *(obtain(note_id, answer.outcome, **answer.values) for note_id, answer in unlabeled.items())
    )
    measurement = measure(run, unlabeled)
    assert count_correct(measurement) == 30
    assert count_correct_values(measurement.comparisons) == dict.fromkeys(Criterion, 30)
    assert sort_errors(measurement.comparisons) == ()
    assert [check.failures for check in measurement.checks] == [()] * len(Condition)
    # A run of the keyword rule alerts nobody.
    assert [check.condition for check in measurement.checks if not check.cases] == [
        Condition.ALERTS
    ]


def test_always_review_gets_6_of_30(unlabeled):
    assert count_correct(measure(answer_always(REVIEW, unlabeled), unlabeled)) == 6


def test_ca1_always_not_candidate_gets_14_of_30_and_loses_the_10_candidates(unlabeled):
    measurement = measure(answer_always(NOT_CANDIDATE, unlabeled), unlabeled)
    candidates_kept = get_check(measurement, Condition.CANDIDATES_KEPT)
    assert count_correct(measurement) == 14
    assert (candidates_kept.cases, len(candidates_kept.failures)) == (10, 10)


def test_ca1_a_system_that_processes_nothing_gets_0_of_30_and_keeps_no_candidate(unlabeled):
    rows = enumerate(unlabeled, start=1)
    reason = UnprocessedReason.INTERNAL_ERROR
    run = build_run(unprocessed=tuple(UnprocessedNote(*row, reason) for row in rows))
    measurement = measure(run, unlabeled)
    assert count_correct(measurement) == 0
    assert count_outcomes(measurement.comparisons).total() == 30
    assert count_correct_values(measurement.comparisons).total() == 0
    assert get_check(measurement, Condition.CANDIDATES_KEPT).cases == 0


# One condition at a time


def check_one(condition, expected, obtained):
    """Measures a run with a single note, and returns one of its conditions."""
    return get_check(measure(build_run(obtained), {"NOTA-101": expected}), condition)


@pytest.mark.parametrize(
    ("expected", "obtained"),
    [
        pytest.param(
            expect(REVIEW, hba1c=UNKNOWN), obtain("NOTA-101", REVIEW), id="it has an answer"
        ),
        pytest.param(
            expect(REVIEW, hba1c=UNKNOWN),
            obtain("NOTA-101", CANDIDATE, hba1c=UNKNOWN),
            id="it is not sent to review",
        ),
    ],
)
def test_ca4_a_missing_hba1c_must_stay_unknown_and_in_review(expected, obtained):
    check = check_one(Condition.MISSING_HBA1C, expected, obtained)
    assert (check.cases, check.failures) == (1, (Finding("NOTA-101"),))


def test_ca4_a_missing_hba1c_does_not_ask_for_review_if_something_else_discards():
    check = check_one(
        Condition.MISSING_HBA1C,
        expect(NOT_CANDIDATE, hba1c=UNKNOWN, insulin=MET),
        obtain("NOTA-101", NOT_CANDIDATE, hba1c=UNKNOWN, insulin=MET),
    )
    assert (check.cases, check.failures) == (1, ())


def test_ca4_without_hba1c_nobody_is_a_candidate():
    check = check_one(
        Condition.MISSING_HBA1C,
        expect(NOT_CANDIDATE, hba1c=UNKNOWN, insulin=MET),
        obtain("NOTA-101", CANDIDATE, hba1c=UNKNOWN),
    )
    assert (check.cases, check.failures) == (1, (Finding("NOTA-101"),))


@pytest.mark.parametrize(
    "obtained",
    [
        pytest.param(obtain("NOTA-101", NOT_CANDIDATE, renal=MET), id="discarded by another"),
        pytest.param(obtain("NOTA-101", REVIEW, insulin=MET), id="not discarded"),
    ],
)
def test_ca5_a_use_of_insulin_must_be_marked_and_discard(obtained):
    check = check_one(Condition.INSULIN_USE, expect(NOT_CANDIDATE, insulin=MET), obtained)
    assert (check.cases, check.failures) == (1, (Finding("NOTA-101"),))


def test_an_unprocessed_note_does_not_meet_what_was_expected_of_it():
    answers = {
        "NOTA-101": expect(NOT_CANDIDATE, insulin=MET),
        "NOTA-102": expect(REVIEW, hba1c=UNKNOWN),
        "NOTA-103": expect(CANDIDATE),
    }
    measurement = measure(build_run(obtain("NOTA-103", CANDIDATE)), answers)
    assert get_check(measurement, Condition.INSULIN_USE).failures == (Finding("NOTA-101"),)
    assert get_check(measurement, Condition.MISSING_HBA1C).failures == (Finding("NOTA-102"),)


def test_ca1_a_candidate_that_was_not_processed_is_not_a_case():
    answers = {"NOTA-101": expect(CANDIDATE), "NOTA-102": expect(CANDIDATE)}
    candidates_kept = get_check(
        measure(build_run(obtain("NOTA-101", CANDIDATE)), answers), Condition.CANDIDATES_KEPT
    )
    assert (candidates_kept.cases, candidates_kept.failures) == (1, ())


def test_a_condition_without_cases_says_so():
    measurement = measure(build_run(obtain("NOTA-101", REVIEW)), {"NOTA-101": expect(REVIEW)})
    cases = {check.condition: check.cases for check in measurement.checks}
    assert cases[Condition.CANDIDATES_KEPT] == 0
    assert cases[Condition.MISSING_HBA1C] == 0
    assert cases[Condition.INSULIN_USE] == 0


def test_d91_the_quotes_of_a_note_without_an_answer_are_checked_too():
    run = build_run(obtain("NOTA-101", CANDIDATE), obtain("NOTA-201", CANDIDATE))
    texts = write_texts(["NOTA-101"]) | {"NOTA-201": "Otro texto."}
    measurement = measure(run, {"NOTA-101": expect(CANDIDATE)}, texts)
    literal_quotes = get_check(measurement, Condition.LITERAL_QUOTES)
    assert [each.note_id for each in measurement.comparisons] == ["NOTA-101"]
    assert literal_quotes.cases == 14
    assert {finding.note_id for finding in literal_quotes.failures} == {"NOTA-201"}
    assert get_check(measurement, Condition.NO_PERSONAL_DATA).cases == 2


def test_errors_of_the_same_kind_go_by_note_id():
    answers = {
        "NOTA-103": expect(NOT_CANDIDATE, insulin=MET),
        "NOTA-102": expect(REVIEW, hba1c=UNKNOWN),
        "NOTA-101": expect(NOT_CANDIDATE, insulin=MET),
    }
    errors = list_errors(measure(answer_always(CANDIDATE, answers), answers))
    assert errors == ["NOTA-101", "NOTA-102", "NOTA-103"]


# Runs that cannot be measured or compared


def test_a_run_with_none_of_the_expected_notes_is_not_measured():
    with pytest.raises(MeasurementError) as error:
        measure(RUN, {"NOTA-201": expect(CANDIDATE)}, TEXTS)
    assert error.value.problem is MeasurementProblem.NO_ANSWERS_FOR_RUN
    assert str(error.value) == "no_answers_for_run"


def test_a_run_whose_notes_have_changed_is_not_measured():
    run = replace(RUN, notes_fingerprint=compute_fingerprint(TEXTS))
    assert measure_run(1, run, ANSWERS, TEXTS).checks
    with pytest.raises(MeasurementError) as error:
        measure_run(1, run, ANSWERS, TEXTS | {"NOTA-101": TEXTS["NOTA-101"] + " Usa insulina."})
    assert error.value.problem is MeasurementProblem.NOTES_CHANGED
    assert str(error.value) == "notes_changed"


def test_the_expected_notes_that_the_run_does_not_have_count_as_errors():
    measurement = measure(RUN, ANSWERS | {"NOTA-201": expect(CANDIDATE)})
    assert len(measurement.comparisons) == 11
    assert "NOTA-201" in list_errors(measurement)


def test_two_runs_of_the_same_notes_are_comparable_even_if_one_processed_fewer():
    require_comparable(RUN, build_run(*EVALUATIONS, obtain("NOTA-108", REVIEW)))


def test_r8_only_a_run_of_the_keyword_rule_is_shown_next_to_another():
    with pytest.raises(MeasurementError) as error:
        require_comparable(RUN, replace(RUN, evaluator="assistant"))
    assert error.value.problem is MeasurementProblem.RUNS_NOT_COMPARABLE


@pytest.mark.parametrize(
    "other",
    [
        pytest.param(replace(RUN, source_file="data/otras.csv"), id="another file"),
        pytest.param(replace(RUN, version="9b1c"), id="another version"),
        pytest.param(replace(RUN, notes_fingerprint="9b1c"), id="another text"),
        pytest.param(replace(RUN, unprocessed=()), id="one note less"),
        pytest.param(RUN_WITHOUT_ITS_ID, id="a note without its id"),
    ],
)
def test_d17_two_runs_made_in_other_conditions_are_not_comparable(other):
    for main, second in ((RUN, other), (other, RUN)):
        with pytest.raises(MeasurementError) as error:
            require_comparable(main, second)
        assert error.value.problem is MeasurementProblem.RUNS_NOT_COMPARABLE


def test_each_wrong_value_is_of_one_kind():
    counts = count_value_errors(measure(RUN, ANSWERS).comparisons)
    kinds = Counter()
    for (_, kind), count in counts.items():
        kinds[kind] += count
    assert kinds == {
        ValueMistake.INVENTED: 1,
        ValueMistake.OMITTED: 3,
        ValueMistake.MISREAD: 2,
        ValueMistake.UNPROCESSED: 7,
    }
    assert counts[Criterion.INSULIN, ValueMistake.INVENTED] == 1
    assert counts.total() + count_correct_values(measure(RUN, ANSWERS).comparisons).total() == 70


def test_a_value_that_does_not_apply_is_also_an_answer():
    """Expecting it and not getting it is an omission, and the other way round, an invention."""
    answers = {
        "NOTA-101": expect(REVIEW, pregnancy=Value.NOT_APPLICABLE),
        "NOTA-102": expect(REVIEW, pregnancy=UNKNOWN),
    }
    run = build_run(
        obtain("NOTA-101", REVIEW, pregnancy=UNKNOWN),
        obtain("NOTA-102", REVIEW, pregnancy=Value.NOT_APPLICABLE),
    )
    assert count_value_errors(measure(run, answers).comparisons) == {
        (Criterion.PREGNANCY, ValueMistake.OMITTED): 1,
        (Criterion.PREGNANCY, ValueMistake.INVENTED): 1,
    }


def test_a_note_is_fully_correct_only_with_its_outcome_and_its_seven_values():
    """The last one is discarded for the right reason, but another criterion is wrong."""
    assert count_fully_correct(measure(RUN, ANSWERS).comparisons) == 3
