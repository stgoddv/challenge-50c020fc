"""Checks the text of the page of the measurement against the published report of the 48 notes."""

import json
import re
from pathlib import Path
from statistics import median

import pytest

import figures
from figures import read_columns, read_figures
from measurement_text import TABLE_HEADER, describe_time_and_cost, read_measurement_text
from strategies import HARDER_COST, OFFICIAL_COST, SECONDS_PER_NOTE, STRATEGY_NAMES

PROJECT = Path(figures.__file__).parent.parent
REPORT = PROJECT / "reports/7-comparacion-48-notas-modelo-local.md"
RECORDINGS = PROJECT / "data/recorded"
# Dollars for a million tokens, from the table of costs of the reports.
INPUT_PRICE, OUTPUT_PRICE = 0.10, 0.50
# The same order in the page and in the columns of the report.
STRATEGIES = tuple(STRATEGY_NAMES)
ANNEX_METRICS = ("Recall", "Precision", "NPV", "Accuracy", "Abstention rate")
HEADINGS = (
    "Qué significa cada columna",
    "Medición oficial (30 notas)",
    "Prueba más exigente: 48 notas",
    "Cosas a notar",
    "Conclusión",
    "Anexo técnico",
)
# What no text of the page says: it does not tell which form is in use, nor recommends one to all.
FORBIDDEN = ("en uso", "la que usamos", "rieles", "por defecto", "recomend", "F1")


def read_page_text():
    """The text of the page, with the place of the official figures left empty."""
    before, after = read_measurement_text()
    return f"{before}\n{after}"


def find_section(title):
    """Returns what the page says under a heading."""
    sections = re.split(r"^### ", read_page_text(), flags=re.MULTILINE)
    return next(each for each in sections if each.startswith(f"{title}\n"))


def read_rows(section):
    """The cells of each row of the table of a section, by the name of its first cell."""
    rows = [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in section.splitlines()
        if line.startswith("| ") and not line.startswith("|---")
    ]
    return {name: cells for name, *cells in rows}


def read_report():
    """The figures and the other rows of each strategy, from the report of the 48 notes."""
    text = REPORT.read_text(encoding="utf-8")
    return read_figures(text), read_columns(text)


def test_the_page_has_its_sections_in_order():
    headings = re.findall(r"^### (.+)$", read_page_text(), flags=re.MULTILINE)
    assert tuple(headings) == HEADINGS


def test_the_page_does_not_choose_a_strategy():
    text = read_page_text()
    assert [word for word in FORBIDDEN if word.lower() in text.lower()] == []


def test_the_three_strategies_are_explained_in_the_order_of_the_tables():
    text = read_page_text()
    places = [text.index(f"- **{STRATEGY_NAMES[each]}:**") for each in STRATEGIES]
    assert places == sorted(places)


def test_the_table_has_the_same_header_as_the_official_figures():
    header = TABLE_HEADER.splitlines()[0]
    assert find_section("Prueba más exigente: 48 notas").count(header) == 1


def test_the_figures_of_the_harder_test_are_the_ones_of_the_report():
    """They are written in the page, so nothing else would notice a mistake."""
    shown = read_rows(find_section("Prueba más exigente: 48 notas"))
    expected = {}
    for strategy, each in zip(STRATEGIES, read_report()[0], strict=True):
        expected[STRATEGY_NAMES[strategy]] = [
            f"**{each.wrongly_discarded}**",
            str(each.false_candidates),
            str(each.unneeded_reviews),
            f"{each.right_outcomes} de {each.total}",
            describe_time_and_cost(strategy, HARDER_COST),
        ]
    shown.pop("Forma")
    assert shown == expected


@pytest.mark.parametrize(
    ("folder", "cost"),
    [
        pytest.param("", OFFICIAL_COST, id="official notes"),
        pytest.param("demanding-notes", HARDER_COST, id="own notes"),
    ],
)
def test_the_time_and_the_costs_are_the_ones_of_the_recordings(folder, cost):
    paid, local = (
        json.loads((RECORDINGS / folder / name).read_text(encoding="utf-8"))["exchanges"]
        for name in ("claude.json", "ollama.json")
    )
    # For a thousand notes, at the price of a million tokens.
    dollars = (
        median(each["input_tokens"] for each in paid) * INPUT_PRICE
        + median(each["output_tokens"] for each in paid) * OUTPUT_PRICE
    ) / 1000
    assert f"{dollars:.2f}".replace(".", ",") == cost
    seconds = median(each["duration_ms"] for each in local) / 1000
    assert f"{seconds:.0f}" == SECONDS_PER_NOTE


def test_the_technical_annex_has_the_percentages_of_the_report():
    shown = read_rows(find_section("Anexo técnico"))
    expected = {
        STRATEGY_NAMES[strategy]: [cells[metric] for metric in ANNEX_METRICS]
        for strategy, cells in zip(STRATEGIES, read_report()[1], strict=True)
    }
    shown.pop("Forma")
    assert shown == expected


def test_the_annex_explains_each_metric():
    annex = find_section("Anexo técnico")
    assert [metric for metric in ANNEX_METRICS if f"- **{metric}:**" not in annex] == []


def read_count(cell):
    """Returns the 19 of «90 % (19 de 21)»."""
    return int(re.search(r"\((\d+) de", cell)[1])


def test_the_advice_of_the_annex_has_the_numbers_of_the_report():
    advice = find_section("Anexo técnico").partition("**Cómo elegir**")[2]
    (ai, verified, rule), (ai_cells, verified_cells, _) = read_report()
    found = read_count(ai_cells["Recall"])
    # The candidates that were not found went to a review only if none was discarded.
    assert ai.lost_candidates == 0
    assert (
        f"De los {ai.candidates} candidatos encontró {found}, "
        f"y los otros {ai.candidates - found} quedaron en «revisar»" in advice
    )
    assert f"El costo son {ai.false_candidates + ai.wrongly_discarded} errores" in advice
    assert f"candidatos a {ai.false_candidates} pacientes que no lo eran" in advice
    assert f"«no candidato» a {ai.wrongly_discarded} que había que revisar" in advice
    assert verified.false_candidates == verified.wrongly_discarded == 0
    reviews = [read_count(cells["Abstention rate"]) for cells in (verified_cells, ai_cells)]
    assert (
        f"dejó {reviews[0]} de las {ai.total} notas para revisar a mano, "
        f"contra {reviews[1]} de la IA sola" in advice
    )
    assert f"perdió a {rule.lost_candidates} de los {rule.candidates} candidatos" in advice


def test_the_things_to_notice_have_the_numbers_of_the_report():
    notice = find_section("Cosas a notar")
    ai, verified, rule = read_report()[0]
    assert ai.lost_candidates == verified.lost_candidates == 0
    assert f"Palabras clave descartó a {rule.lost_candidates}." in notice
    others = ai.total - ai.right_outcomes
    assert (
        f"clasificó bien {ai.right_outcomes} de {ai.total} notas. De las otras {others}:" in notice
    )
    assert f"- {ai.false_candidates} quedaron como «posible candidato» sin serlo." in notice
    assert f"- {ai.unneeded_reviews} quedaron en «revisar» sin necesidad." in notice
    assert f"- {ai.wrongly_discarded} quedó en «no candidato» y debía quedar en «revisar»" in notice
    assert ai.false_candidates + ai.unneeded_reviews + ai.wrongly_discarded == others
    unneeded = verified.unneeded_reviews
    sentence = (
        f"clasificó bien {verified.right_outcomes} de {verified.total} notas. Las otras {unneeded}"
    )
    assert sentence in notice
    assert verified.false_candidates == verified.wrongly_discarded == 0
    assert f"de las {ai.total} notas se usaron" in notice


@pytest.mark.parametrize("name", [STRATEGY_NAMES[each] for each in STRATEGIES])
def test_every_strategy_is_in_both_tables(name):
    page = read_page_text()
    assert page.count(f"| {name} |") == 2
