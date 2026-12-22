"""Checks the figures of the measurement against the reports that come with the project."""

from pathlib import Path

import pytest

import figures
from figures import UnreadableFiguresError, read_figures
from strategies import STRATEGY_NAMES

WEBAPP = Path(figures.__file__).parent
REPORTS = WEBAPP.parent / "reports"
NEW_NOTES = REPORTS / "7-tercera-medicion-estrategias-modelo-local.md"
OFFICIAL = REPORTS / "11-tercera-medicion-oficial-estrategias-modelo-local.md"
MEASUREMENT = (WEBAPP / "measurement.md").read_text(encoding="utf-8")
# The name of each strategy in the page, in the order of the columns of both reports.
COLUMNS = (
    "IA sin rieles",
    "IA con rieles (en uso)",
    "IA con rieles y segunda lectura",
    "Palabras clave, sin IA",
)


def read_published(path):
    """The figures of a report."""
    return read_figures(path.read_text(encoding="utf-8"))


def test_the_published_figures_are_the_ones_of_the_report():
    """They are written in the page, so nothing else would notice a mistake."""
    rows = [
        [cell.strip(" *") for cell in line.strip("|").split("|")]
        for line in MEASUREMENT.splitlines()
        if line.count("|") == 6 and " de " in line
    ]
    shown = {name: tuple(cells) for name, *cells in rows if name in COLUMNS}
    expected = {}
    for name, each in zip(COLUMNS, read_published(NEW_NOTES), strict=True):
        lost, candidates = each.lost_candidates.partition(",")[0].split(" de ")
        expected[name] = (
            f"{int(candidates) - int(lost)} de {candidates}",
            each.right_outcomes,
            str(each.unneeded_reviews),
            str(each.false_candidates),
        )
    assert shown == expected


def test_the_four_strategies_are_explained():
    assert all(f"| **{name}**" in MEASUREMENT for name in STRATEGY_NAMES.values())


def test_the_official_figures_are_read_from_the_table():
    for each in read_published(OFFICIAL):
        assert (each.lost_candidates, each.right_outcomes) == ("0 de 10", "30 de 30")
        assert (each.unneeded_reviews, each.false_candidates) == (0, 0)
        assert each.right_values == "210 de 210"


def test_a_note_that_was_not_processed_is_not_an_unneeded_review():
    table = OFFICIAL.read_text(encoding="utf-8")
    table = table.replace("**30 de 30**", "**27 de 30**")
    table = table.replace("| No procesadas | 0 | 0 ", "| No procesadas | 3 | 2 ")
    assert [each.unneeded_reviews for each in read_figures(table)] == [0, 1, 3, 3]


@pytest.mark.parametrize(
    ("text", "other"),
    [
        ("Candidatos falsos", "Otro nombre"),
        ("| Candidatos falsos | 0 ", "| Candidatos falsos | ninguno "),
        ("| Candidatos falsos | 0 ", "| Candidatos falsos "),
        ("**30 de 30**", "todas"),
    ],
    ids=["name", "word", "missing cell", "ratio"],
)
def test_a_table_that_is_not_the_expected_one_gives_no_figure(text, other):
    table = OFFICIAL.read_text(encoding="utf-8")
    assert text in table
    with pytest.raises(UnreadableFiguresError):
        read_figures(table.replace(text, other))


def test_without_a_table_there_is_no_figure():
    with pytest.raises(UnreadableFiguresError):
        read_figures("")
