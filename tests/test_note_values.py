"""Checks which numbers and dates are read in a text, and where."""

from decimal import Decimal

import pytest

from eligibility_cases import days
from trial_screening.notes.values import Found, find_dates, find_numbers


@pytest.mark.parametrize(
    ("text", "numbers"),
    [
        ("8,4 %", ["8.4"]),
        ("8.4", ["8.4"]),
        ("8,45", ["8.45"]),
        ("72mL/min", ["72"]),
        ("10", ["10"]),
        ("HbA1c 8,4", ["8.4"]),
        ("2019. 1000 mg", ["2019", "1000"]),
        ("La VFG es 72.", ["72"]),
    ],
)
def test_d5_a_number_is_read_with_a_comma_or_a_point(text, numbers):
    assert [found.content for found in find_numbers(text)] == [Decimal(each) for each in numbers]


@pytest.mark.parametrize("text", ["250.000", "1.000", "ABC-75"])
def test_d5_a_number_with_thousands_or_inside_a_code_is_not_read(text):
    assert list(find_numbers(text)) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("marzo de 2020", days("2020-03-01", "2020-03-31")),
        ("MARZO DEL 2020", days("2020-03-01", "2020-03-31")),
        ("marzo 2020", days("2020-03-01", "2020-03-31")),
        ("5 de marzo de 2020", days("2020-03-01", "2020-03-31")),
        ("febrero de 2024", days("2024-02-01", "2024-02-29")),
        ("setiembre de 2021", days("2021-09-01", "2021-09-30")),
        ("2018", days("2018-01-01", "2018-12-31")),
    ],
)
def test_d5_a_date_is_every_day_that_the_text_allows(text, expected):
    assert [found.content for found in find_dates(text)] == [expected]


@pytest.mark.parametrize(
    "text",
    ["2019-2023", "03/2026", "12-03-2026", "ABC-2019", "mayo de 23", "marzo", "2025-26", "2025–26"],
)
def test_d5_a_date_in_another_form_is_not_read(text):
    assert list(find_dates(text)) == []


@pytest.mark.parametrize("text", ["8,4-8,6", "8,4–8,6"])
def test_the_ends_of_a_range_are_not_read(text):
    assert list(find_numbers(text)) == []


def test_every_number_comes_with_its_position():
    assert list(find_numbers("VFG 72, HbA1c 8,4 %")) == [
        Found(Decimal("72"), 4, 6),
        Found(Decimal("8.4"), 14, 17),
    ]


def test_every_date_comes_with_its_position():
    assert list(find_dates("En 2018 y en marzo de 2020.")) == [
        Found(days("2018-01-01", "2018-12-31"), 3, 7),
        Found(days("2020-03-01", "2020-03-31"), 13, 26),
    ]


def test_a_limited_search_keeps_the_positions_of_the_whole_text():
    text = "VFG 72, HbA1c 8,4 %, VFG 80"
    assert list(find_numbers(text, 8, 19)) == [Found(Decimal("8.4"), 14, 17)]
    assert list(find_dates("2018, 2019, 2020", 5, 10)) == [
        Found(days("2019-01-01", "2019-12-31"), 6, 10)
    ]


def test_a_limited_search_does_not_read_half_a_number():
    assert list(find_numbers("HbA1c 8,4", 4)) == [Found(Decimal("8.4"), 6, 9)]
