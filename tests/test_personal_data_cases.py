"""Runs the written cases of personal data.

A case that the rules do not claim to cover never fails: it counts as "xfailed" in the summary if
some of its data stayed visible.
"""

import re
import tomllib
from pathlib import Path

import pytest

from trial_screening.privacy.redaction import redact
from trial_screening.privacy.review import (
    AuthorizedText,
    PossiblePersonalDataError,
    find_personal_data,
)
from trial_screening.privacy.text import Marker

CASES_PATH = Path(__file__).parent.parent / "data" / "trap-cases" / "personal-data.toml"
MINIMUM_PART_LENGTH = 3
MINIMUM_DIGITS = 7


def load_cases(is_covered):
    """Returns the covered or the uncovered cases, each one named by its id."""
    cases = tomllib.loads(CASES_PATH.read_text(encoding="utf-8"))["case"]
    return [pytest.param(case, id=case["id"]) for case in cases if case["covered"] is is_covered]


def split_parts(text):
    """Splits by everything that is not a letter or a digit, and drops the short parts."""
    parts = re.findall(r"[^\W_]+", text)
    return {part for part in parts if len(part) >= MINIMUM_PART_LENGTH}


def remove_all(text, values):
    """Takes out every value, the longest first, because one may contain another."""
    for value in sorted(values, key=len, reverse=True):
        text = text.replace(value, " ")
    return text


def find_visible_parts(original, sent, must_hide):
    """Returns the parts of the data still visible, unless the note also has them elsewhere."""
    parts = {part for value in must_hide for part in split_parts(value)}
    elsewhere = split_parts(remove_all(original, must_hide))
    return (parts - elsewhere) & split_parts(remove_all(sent, Marker))


def find_data_sent(case):
    """Returns the parts of the data that would reach the model: none if the review blocks it."""
    try:
        sent = AuthorizedText(redact(case["text"])).text
    except PossiblePersonalDataError:
        return set()
    return find_visible_parts(case["text"], sent, case["must_hide"])


@pytest.mark.parametrize(
    ("original", "sent", "must_hide", "visible"),
    [
        ("Es 9 5550 4321.", "Es [TELEFONO] 4321.", ["9 5550 4321"], {"4321"}),
        ("Es 9 5550 4321.", "Es [TELEFONO].", ["9 5550 4321"], set()),
        ("Rosa Mayo, en Mayo.", "[NOMBRE], en Mayo.", ["Rosa Mayo"], set()),
        ("Rosa Soto. Rosa va.", "[NOMBRE]. Rosa va.", ["Rosa", "Rosa Soto"], {"Rosa"}),
        ("Nombre: NOMBRE", "Nombre: [NOMBRE]", ["NOMBRE"], set()),
    ],
)
def test_a_half_hidden_value_is_detected(original, sent, must_hide, visible):
    assert find_visible_parts(original, sent, must_hide) == visible


@pytest.mark.parametrize("case", load_cases(is_covered=True))
def test_u4_no_part_of_covered_personal_data_is_sent(case):
    assert find_data_sent(case) == set()


@pytest.mark.parametrize("case", load_cases(is_covered=True))
def test_the_clinical_text_of_a_covered_case_stays_visible(case):
    redacted = redact(case["text"]).text
    assert [kept for kept in case["must_keep"] if kept not in redacted] == []


@pytest.mark.parametrize("case", load_cases(is_covered=True))
def test_the_review_alone_blocks_covered_emails_and_numbers(case):
    has_email_or_number = any(
        "@" in value or len(re.findall(r"\d", value)) >= MINIMUM_DIGITS
        for value in case["must_hide"]
    )
    if not has_email_or_number:
        pytest.skip("only names")
    assert find_personal_data(case["text"], frozenset())


@pytest.mark.parametrize("case", load_cases(is_covered=False))
def test_d45_uncovered_personal_data_is_reported_without_failing(case):
    if find_data_sent(case):
        pytest.xfail("declared as not covered")
