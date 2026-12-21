"""The fixed text of the page of the measurement, where the figures of a run go in the middle."""

from pathlib import Path

from strategies import HARDER_COST, SECONDS_PER_NOTE, STRATEGIES, Strategy
from trial_screening.domain import Evaluator

MEASUREMENT = Path(__file__).with_name("measurement.md")
# Where the text leaves room for the figures of the chosen evaluation.
OFFICIAL_FIGURES = "{official}"
# From the most to the least serious. The text of the page has the same table.
TABLE_HEADER = """\
| Forma | Descartadas por error | Marcadas candidato por error | Revisión innecesaria \
| Bien clasificadas | Tiempo y costo |
|---|---|---|---|---|---|"""


def describe_time_and_cost(strategy: Strategy, cost: str) -> str:
    """Returns the time and cost of a strategy, ready for Markdown, where a dollar sign is math.

    A no-break space keeps each amount in one line when a narrow window squeezes the table.
    """
    if strategy is Evaluator.KEYWORD_RULE:
        return "US\\$\u00a00"
    return f"{SECONDS_PER_NOTE}\u00a0s · US\\$\u00a0{cost}"


def read_measurement_text() -> tuple[str, str]:
    """Returns the text before the figures of the evaluation, and the text after them."""
    before, after = MEASUREMENT.read_text(encoding="utf-8").split(OFFICIAL_FIGURES)
    costs = {each.value: describe_time_and_cost(each, HARDER_COST) for each in STRATEGIES}
    return before, after.format(time_and_cost=costs)
