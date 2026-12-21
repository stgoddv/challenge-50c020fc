"""The three strategies, and which saved runs come from the same press of «Evaluar»."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from trial_screening.domain import Evaluator, Verification
from trial_screening.storage import SavedRun

type Strategy = Verification | Evaluator

# In the order that they are shown.
STRATEGY_NAMES: dict[Strategy, str] = {
    Verification.NONE: "IA",
    Verification.CODE: "IA con verificación extra",
    Evaluator.KEYWORD_RULE: "Palabras clave",
}
STRATEGIES = tuple(STRATEGY_NAMES)
# Seconds per note with the local model, and the estimated cost of 1,000 notes with Claude Haiku.
# Every table of the measurement takes them from here. A no-break space keeps each amount in one
# line when a narrow window squeezes the table.
TIME_AND_COST: dict[Strategy, str] = {
    Verification.NONE: "6\u00a0s · US$\u00a01,07",
    Verification.CODE: "6\u00a0s · US$\u00a01,07",
    Evaluator.KEYWORD_RULE: "US$\u00a00",
}
# The one whose alerts a doctor sees.
STRATEGY_FOR_DOCTORS = Verification.CODE
# In the order that they are evaluated, which evaluate_strategies relies on. The first one asks the
# model, and the others read what it answered. The one for doctors goes first so that a
# cancellation leaves it saved. The keyword rule goes last.
EVALUATION_ORDER = (Verification.CODE, Verification.NONE, Evaluator.KEYWORD_RULE)
# A run starts once the model has answered, so the three of an evaluation start within seconds. Two
# commands that somebody writes in a terminal take longer.
MAXIMUM_SECONDS_BETWEEN_RUNS = 60


@dataclass(frozen=True)
class SavedEvaluation:
    """The runs that were saved with one press, and its place among the others."""

    number: int
    runs: tuple[SavedRun, ...]

    @property
    def run_for_doctors(self) -> SavedRun | None:
        """The run that a doctor and the team see, or None if it was not saved."""
        return self.find_run(STRATEGY_FOR_DOCTORS)

    @property
    def missing(self) -> tuple[Strategy, ...]:
        """The strategies that were not saved: one failed, or somebody cancelled."""
        return tuple(each for each in STRATEGIES if self.find_run(each) is None)

    def find_run(self, strategy: Strategy) -> SavedRun | None:
        """Returns the run of a strategy, if it was saved."""
        return next((run for run in self.runs if find_strategy(run) is strategy), None)


def find_strategy(run: SavedRun) -> Strategy:
    """Returns the strategy of a run. Only the keyword rule has nothing to verify."""
    return run.verification or run.evaluator


def group_runs(saved_runs: Iterable[SavedRun]) -> tuple[SavedEvaluation, ...]:
    """Puts together the runs of each press, the oldest first.

    The database does not say it. The number of an evaluation never changes, because it depends only
    on the runs before it.
    """
    groups: list[list[SavedRun]] = []
    for run in saved_runs:
        if groups and _follows(groups[-1][-1], run):
            groups[-1].append(run)
        else:
            groups.append([run])
    return tuple(SavedEvaluation(place, tuple(group)) for place, group in enumerate(groups, 1))


def name_strategies(strategies: Sequence[Strategy]) -> str:
    """Returns the names of these strategies, separated by a semicolon."""
    return "; ".join(STRATEGY_NAMES[each] for each in strategies)


def _follows(previous: SavedRun, run: SavedRun) -> bool:
    """Tells whether a run is the next one of the same press."""
    seconds = (run.started_at - previous.started_at).total_seconds()
    return (
        EVALUATION_ORDER.index(find_strategy(run)) > EVALUATION_ORDER.index(find_strategy(previous))
        and (run.source_file, run.note_count) == (previous.source_file, previous.note_count)
        and seconds < MAXIMUM_SECONDS_BETWEEN_RUNS
    )
