"""Checks that the figures are read from the table of the command, as the page needs them."""

from pathlib import Path

import pytest

import figures
from figures import UnreadableFiguresError, read_figures

REPORTS = Path(figures.__file__).parent.parent / "reports"
OFFICIAL = REPORTS / "11-tercera-medicion-oficial-estrategias-modelo-local.md"


def test_the_official_figures_are_read_from_the_table():
    for each in read_figures(OFFICIAL.read_text(encoding="utf-8")):
        assert (each.lost_candidates, each.candidates) == (0, 10)
        assert (each.right_outcomes, each.total) == (30, 30)
        assert (each.wrongly_discarded, each.unneeded_reviews, each.false_candidates) == (0, 0, 0)


def test_a_discard_is_wrong_for_a_candidate_and_for_anyone_else():
    table = OFFICIAL.read_text(encoding="utf-8")
    table = table.replace(
        "| Candidatos descartados por error | 0 de 10 ",
        "| Candidatos descartados por error | 2 de 10 ",
        1,
    )
    table = table.replace(
        "| Otros descartes equivocados | 0 de 6 ", "| Otros descartes equivocados | 1 de 6 ", 1
    )
    assert [each.wrongly_discarded for each in read_figures(table)][0] == 3


def test_the_unneeded_reviews_and_the_unprocessed_notes_are_read_from_their_rows():
    table = OFFICIAL.read_text(encoding="utf-8")
    table = table.replace("| Revisión innecesaria | 0 | 0 ", "| Revisión innecesaria | 0 | 1 ")
    table = table.replace("| No procesadas | 0 | 0 ", "| No procesadas | 3 | 2 ")
    figures_by_run = read_figures(table)
    assert [each.unneeded_reviews for each in figures_by_run] == [0, 1, 0]
    assert [each.unprocessed for each in figures_by_run] == [3, 2, 0]


@pytest.mark.parametrize(
    ("text", "other"),
    [
        ("Candidatos falsos", "Otro nombre"),
        ("| Candidatos falsos | 0 ", "| Candidatos falsos | ninguno "),
        ("| Candidatos falsos | 0 ", "| Candidatos falsos "),
        ("**30 de 30**", "todas"),
        ("Revisión innecesaria", "Revisión de más"),
    ],
    ids=["name", "word", "missing cell", "ratio", "unneeded reviews"],
)
def test_a_table_that_is_not_the_expected_one_gives_no_figure(text, other):
    table = OFFICIAL.read_text(encoding="utf-8")
    assert text in table
    with pytest.raises(UnreadableFiguresError):
        read_figures(table.replace(text, other))


def test_without_a_table_there_is_no_figure():
    with pytest.raises(UnreadableFiguresError):
        read_figures("")
