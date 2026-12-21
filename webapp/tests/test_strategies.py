"""Checks which runs are taken as the ones of the same press. The database does not say it."""

from datetime import UTC, datetime, timedelta

from strategies import group_runs
from trial_screening.domain import Evaluator, Verification
from trial_screening.storage import SavedRun

SECOND, CODE, NONE = Verification.SECOND_ROUND, Verification.CODE, Verification.NONE
RULE = Evaluator.KEYWORD_RULE
PRESS = (SECOND, CODE, NONE, RULE)
START = datetime(2026, 12, 21, 11, 0, tzinfo=UTC)


def build_runs(*strategies, seconds_apart=1, **changes):
    """Runs of these strategies, each one a moment after the previous one."""
    values = {"source_file": "notes.csv", "note_count": 60} | changes
    return [
        SavedRun(
            run_id=place + 1,
            evaluator=RULE if each is RULE else Evaluator.ASSISTANT,
            started_at=START + timedelta(seconds=place * seconds_apart),
            verification=None if each is RULE else each,
            **values,
        )
        for place, each in enumerate(strategies)
    ]


def count_by_evaluation(runs):
    """How many runs each evaluation has."""
    return [len(each.runs) for each in group_runs(runs)]


def test_the_four_runs_of_a_press_are_one_evaluation():
    [evaluation] = group_runs(build_runs(*PRESS))
    assert evaluation.number == 1
    assert evaluation.missing == ()
    assert evaluation.run_in_use.run_id == 2


def test_two_presses_in_a_row_are_two_evaluations():
    assert count_by_evaluation(build_runs(*PRESS, *PRESS)) == [4, 4]


def test_one_that_was_cancelled_does_not_take_runs_of_the_next_one():
    for saved in (1, 2, 3):
        assert count_by_evaluation(build_runs(*PRESS[:saved], *PRESS)) == [saved, 4]
    [cancelled, _] = group_runs(build_runs(SECOND, *PRESS))
    assert cancelled.run_in_use is None


def test_one_that_failed_is_missing_and_the_others_stay_together():
    [first, second] = group_runs(build_runs(*PRESS, CODE, NONE, RULE))
    assert first.missing == ()
    assert second.missing == (SECOND,)


def test_the_runs_of_somebody_writing_commands_are_apart():
    assert count_by_evaluation(build_runs(CODE, NONE, seconds_apart=60)) == [1, 1]


def test_other_notes_are_another_evaluation():
    code = build_runs(CODE)
    assert count_by_evaluation(code + build_runs(NONE, note_count=30)) == [1, 1]
    assert count_by_evaluation(code + build_runs(NONE, source_file="own.toml")) == [1, 1]


def test_the_numbers_do_not_change_when_more_runs_are_saved():
    runs = build_runs(*PRESS, SECOND, CODE, *PRESS)
    numbers = {}
    for count in range(1, len(runs) + 1):
        for evaluation in group_runs(runs[:count]):
            for run in evaluation.runs:
                assert numbers.setdefault(run.run_id, evaluation.number) == evaluation.number
