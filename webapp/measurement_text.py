"""The fixed text of the page of the measurement, where the figures of a run go in the middle."""

from pathlib import Path

from strategies import TIME_AND_COST, Strategy

MEASUREMENT = Path(__file__).with_name("measurement.md")
# Where the text leaves room for the figures of the chosen evaluation.
OFFICIAL_FIGURES = "{official}"
# From the most to the least serious. The text of the page has the same table.
TABLE_HEADER = """\
| Forma | **Descartadas por error** | Marcadas candidato por error | Revisión innecesaria \
| Bien clasificadas | Tiempo y costo |
|---|---|---|---|---|---|"""


def describe_time_and_cost(strategy: Strategy) -> str:
    """Returns the time and cost of a strategy, ready for Markdown, where a dollar sign is math."""
    return TIME_AND_COST[strategy].replace("$", "\\$")


def read_measurement_text() -> tuple[str, str]:
    """Returns the text before the figures of the evaluation, and the text after them."""
    before, after = MEASUREMENT.read_text(encoding="utf-8").split(OFFICIAL_FIGURES)
    costs = {strategy.value: describe_time_and_cost(strategy) for strategy in TIME_AND_COST}
    return before, after.format(time_and_cost=costs)
