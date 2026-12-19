"""Reads the numbers and dates written in a text. What it does not recognize is not returned."""

import re
from calendar import monthrange
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from typing import NamedTuple

from trial_screening.domain import DateRange

MONTH_NUMBERS = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}

# Editors turn the dash of a range into a longer one.
_DASH = r"\-\u2013"
# Three digits after the sign are thousands, not decimals: "250.000" is not read.
NUMBER = re.compile(rf"(?<!\w)(?<!\d[.,])(?<!\w[{_DASH}])\d+(?:[.,]\d{{1,2}})?(?![.,{_DASH}]?\d)")
# A year next to a dash or a bar belongs to a range, a code or a date in another form.
_YEAR = rf"(?<!\w)(?<!\w[{_DASH}/])(?<!\d[.,])(?:19|20)\d{{2}}(?!\w)(?![{_DASH}/]\w)(?![.,]\d)"
DATE = re.compile(
    rf"(?:(?<!\w)(?P<month>{'|'.join(MONTH_NUMBERS)})\s+(?:del?\s+)?)?(?P<year>{_YEAR})",
    re.IGNORECASE,
)


class Found[Content](NamedTuple):
    """Something read in a text, and where it is."""

    content: Content
    start: int
    end: int

    @property
    def span(self) -> tuple[int, int]:
        """Where it starts and ends."""
        return self.start, self.end


def find_numbers(text: str, start: int = 0, end: int | None = None) -> Iterator[Found[Decimal]]:
    """Finds every number between two positions, with a comma or a point for its decimals."""
    for match in NUMBER.finditer(text, start, len(text) if end is None else end):
        yield Found(Decimal(match.group().replace(",", ".")), *match.span())


def find_dates(text: str, start: int = 0, end: int | None = None) -> Iterator[Found[DateRange]]:
    """Finds every month with its year, or year alone, between two positions."""
    for match in DATE.finditer(text, start, len(text) if end is None else end):
        yield Found(_read_date(match["month"], int(match["year"])), *match.span())


def _read_date(month_name: str | None, year: int) -> DateRange:
    """Returns every day of the month, or of the whole year if there is no month."""
    if month_name is None:
        return DateRange(date(year, 1, 1), date(year, 12, 31))
    month = MONTH_NUMBERS[month_name.lower()]
    _, last_day = monthrange(year, month)
    return DateRange(date(year, month, 1), date(year, month, last_day))
