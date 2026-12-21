"""Reads the figures of each strategy from the table that the command of comparing writes."""

import re
from dataclasses import dataclass

from trial_screening.measurement.report import NO_CASES

LOST_CANDIDATES = "Candidatos descartados por error"
OTHER_DISCARDED = "Otros descartes equivocados"
RIGHT_OUTCOMES = "Resultados correctos"
FALSE_CANDIDATES = "Candidatos falsos"
UNPROCESSED = "No procesadas"
RIGHT_VALUES = "Criterios correctos, de 7 por nota"
SECONDS = "Segundos por nota (mediana / máximo)"
CELL_BORDERS = " *"
RATIO = re.compile(r"(\d+) de (\d+)")


class UnreadableFiguresError(Exception):
    """The table does not have what is expected, so no figure is shown."""

    def __init__(self) -> None:
        """Uses a fixed code as the whole message."""
        super().__init__("unreadable_figures")


@dataclass(frozen=True)
class Figures:
    """What a strategy got right and wrong, in the words of the command."""

    lost_candidates: str
    right_outcomes: str
    unneeded_reviews: int
    false_candidates: int
    right_values: str
    seconds: str


def read_figures(comparison: str) -> tuple[Figures, ...]:
    """Returns the figures of each run, in the order of the columns."""
    rows = [
        [cell.strip(CELL_BORDERS) for cell in line.strip("|").split("|")]
        for line in comparison.splitlines()
        if line.startswith("| ")
    ]
    try:
        names, *columns = zip(*rows, strict=True)
        return tuple(_read_column(dict(zip(names, column, strict=True))) for column in columns)
    except (KeyError, ValueError):
        raise UnreadableFiguresError from None


def _read_column(cells: dict[str, str]) -> Figures:
    """Puts together the figures of a run. Each row is found by its name, not by its place."""
    right, total = _read_ratio(cells[RIGHT_OUTCOMES])
    lost, _ = _read_ratio(cells[LOST_CANDIDATES])
    other_discarded, _ = _read_ratio(cells[OTHER_DISCARDED])
    false_candidates, unprocessed = int(cells[FALSE_CANDIDATES]), int(cells[UNPROCESSED])
    return Figures(
        lost_candidates=cells[LOST_CANDIDATES],
        right_outcomes=cells[RIGHT_OUTCOMES],
        # The table does not give it, but every other wrong outcome is in one of its rows.
        unneeded_reviews=total - right - lost - other_discarded - false_candidates - unprocessed,
        false_candidates=false_candidates,
        right_values=cells[RIGHT_VALUES],
        seconds=cells[SECONDS],
    )


def _read_ratio(cell: str) -> tuple[int, int]:
    """Returns both numbers of "2 de 5", or zeros if there was nothing to count."""
    if cell.startswith(NO_CASES):
        return 0, 0
    found = RATIO.match(cell)
    if found is None:
        raise ValueError("a cell without its two numbers")
    return int(found[1]), int(found[2])
