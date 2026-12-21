"""Reads what a note says next to each name of a criterion, without knowing what the model said.

It is the second reader, much more basic than the model: what it does not recognize is not read.
"""

import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from functools import partial

from trial_screening.domain import (
    Criterion,
    DateRange,
    DiabetesType,
    Diagnosis,
    InsulinUse,
    NoReading,
    ParticipationStatus,
    PregnancyStatus,
    RenalStatement,
    StudyParticipation,
    UnknownReason,
)
from trial_screening.notes.quotes import find_sentence
from trial_screening.notes.values import Found, find_dates, find_numbers
from trial_screening.privacy.text import fold
from trial_screening.study.names import MENTION_NAMES

type Span = tuple[int, int]

# The cut in segments is repeated in keyword_rule.py on purpose: a change here must not reach it.
# A comma or a period between two digits belongs to a number.
SEGMENT_END = re.compile(r"[;\r\n]|(?<!\d)[.,]|[.,](?!\d)")

# Everything below is searched in the folded text, without capitals or accents.
NAMES = {
    criterion: re.compile(rf"\b(?:{'|'.join(re.escape(fold(name)) for name in names)})\b")
    for criterion, names in MENTION_NAMES.items()
}
# "VFGe" is also the exam. Only a second answer of the model may need it.
NAME_STARTS = {
    criterion: re.compile(rf"\b(?:{'|'.join(re.escape(fold(name)) for name in names)})")
    for criterion, names in MENTION_NAMES.items()
}
YEARS = re.compile(r"\s*anos\b")
DIABETES_TYPE = re.compile(r"\btipo [12]\b")
STUDY = re.compile(r"\bestudios?\b")
DENIAL_BEFORE = re.compile(r"\b(?:no|sin)\b")
DENIAL_AFTER = re.compile(r"\bnegativ[oa]\b")
MEDICATION_LIST = re.compile(r"medicamentos:\s*\S")
BETWEEN_NAME_AND_NUMBER = re.compile(r"\s*(?:estimada\s*)?:?\s*")
# After a number, a word with a bar or a percent sign is a unit, and it has to be the expected one.
HBA1C_FOREIGN_UNIT = re.compile(r"(?!\s*%)\s*\S*[/%]")
RENAL_FOREIGN_UNIT = re.compile(r"(?!\s*ml/min)\s*\S*[/%]")

SEVERE_RENAL_FAILURE = "insuficiencia renal grave"
CURRENT_PARTICIPATION = "participa"
TYPE_BY_WORDS = {"tipo 1": DiabetesType.TYPE_1, "tipo 2": DiabetesType.TYPE_2}
NO_DATE = NoReading(UnknownReason.MISSING)


@dataclass(frozen=True)
class Mention[Content]:
    """What the code reads next to a name of the criterion, and where.

    It goes from the first to the last word used. The fact is the number, the type of diabetes or,
    in a statement, the name itself. The denial is the word that denies it.
    """

    content: Content
    start: int
    end: int
    fact: Span
    date: Span | None = None
    denial: Span | None = None


@dataclass(frozen=True)
class _Name:
    """A name of a criterion in the note, and the segment where its fact has to be."""

    text: str = field(repr=False)
    folded: str = field(repr=False)
    start: int
    end: int
    segment_start: int
    segment_end: int


def read_mentions(text: str, criterion: Criterion) -> tuple[Mention, ...]:
    """Reads the fact next to every name of a criterion, in the order of the note."""
    read = READERS[criterion]
    mentions = (read(name) for name in _find_names(text, criterion))
    return tuple(mention for mention in mentions if mention is not None)


def find_segments(text: str, criterion: Criterion) -> Iterator[Span]:
    """Finds the segments that name a criterion, even if its fact cannot be read."""
    for name in _find_names(text, criterion):
        yield name.segment_start, name.segment_end


def find_name_starts(text: str, criterion: Criterion, within: Span) -> Iterator[Span]:
    """Finds the names of a criterion in a piece of the text, even if a longer word goes on."""
    for match in NAME_STARTS[criterion].finditer(fold(text), *within):
        yield match.span()


def widen_to_segments(text: str, span: Span) -> Span:
    """Returns the limits of the segments that a piece of the text touches, all together."""
    start, end = span
    touched = [each for each in _split_segments(text) if each[0] < end and start < each[1]]
    return touched[0][0], touched[-1][1]


def find_medication_list(text: str, position: int) -> Span | None:
    """Returns the limits of the sentence around a position, if it is a list of medications."""
    start, end = find_sentence(text, position)
    return (start, end) if MEDICATION_LIST.match(fold(text), start, end) else None


def _find_names(text: str, criterion: Criterion) -> Iterator[_Name]:
    """Finds every name of a criterion, as a whole word."""
    folded = fold(text)
    for start, end in _split_segments(text):
        for match in NAMES[criterion].finditer(folded, start, end):
            yield _Name(text, folded, *match.span(), start, end)


def _split_segments(text: str) -> Iterator[Span]:
    """Returns the limits of each piece of text between punctuation signs."""
    start = 0
    for separator in SEGMENT_END.finditer(text):
        yield start, separator.start()
        start = separator.end()
    yield start, len(text)


# The fact next to a name


def _read_age(name: _Name) -> Mention[Decimal] | None:
    """Reads the number next to "años". With two, one of them may be a duration."""
    ages = [
        (number, years)
        for number in find_numbers(name.text, name.segment_start, name.segment_end)
        if (years := YEARS.match(name.folded, number.end, name.segment_end))
    ]
    if len(ages) != 1:
        return None
    number, years = ages[0]
    return _build_mention(name, number.content, years.span(), fact=number.span)


def _read_diagnosis(name: _Name) -> Mention[Diagnosis]:
    """Reads the type after the name, and the date. Without one of them, it says so."""
    words = DIABETES_TYPE.search(name.folded, name.end, name.segment_end)
    diabetes_type = TYPE_BY_WORDS[words.group()] if words else DiabetesType.UNSPECIFIED
    when = _find_only_date(name)
    diagnosis = Diagnosis(diabetes_type, when.content if when else NO_DATE)
    return _build_mention(name, diagnosis, fact=words and words.span(), date=when and when.span)


def _read_number(foreign_unit: re.Pattern, name: _Name) -> Mention[Decimal] | None:
    """Reads the number that follows the name, unless it has a sign, other words or other unit."""
    start = BETWEEN_NAME_AND_NUMBER.match(name.folded, name.end, name.segment_end).end()
    number = next(find_numbers(name.text, start, name.segment_end), None)
    if number is None or number.start != start:
        return None
    if foreign_unit.match(name.folded, number.end, name.segment_end):
        return None
    return _build_mention(name, number.content, fact=number.span)


def _read_renal(name: _Name) -> Mention[Decimal | RenalStatement] | None:
    """Reads the filtration rate, or the words of the criterion."""
    if name.folded[name.start : name.end] != SEVERE_RENAL_FAILURE:
        return _read_number(RENAL_FOREIGN_UNIT, name)
    return _read_statement(RenalStatement.SEVERE_FAILURE, RenalStatement.NO_SEVERE_FAILURE, name)


def _read_statement[Content](stated: Content, denied: Content, name: _Name) -> Mention[Content]:
    """Reads a name that says something by itself, unless it is denied."""
    denial = _find_denial(name)
    return _build_mention(name, denied if denial else stated, denial=denial)


def _read_participation(name: _Name) -> Mention[StudyParticipation] | None:
    """Reads whether the patient takes part in a study, or when they did."""
    study = STUDY.search(name.folded, name.segment_start, name.segment_end)
    if study is None:
        return None
    denial = _find_denial(name)
    if denial:
        participation = StudyParticipation(ParticipationStatus.NONE)
        return _build_mention(name, participation, study.span(), denial=denial)
    if name.folded[name.start : name.end] == CURRENT_PARTICIPATION:
        return _build_mention(name, StudyParticipation(ParticipationStatus.CURRENT), study.span())
    when = _find_only_date(name)
    participation = StudyParticipation(ParticipationStatus.PAST, when.content if when else NO_DATE)
    return _build_mention(name, participation, study.span(), date=when and when.span)


READERS: Mapping[Criterion, Callable[[_Name], Mention | None]] = {
    Criterion.AGE: _read_age,
    Criterion.DIAGNOSIS: _read_diagnosis,
    Criterion.HBA1C: partial(_read_number, HBA1C_FOREIGN_UNIT),
    Criterion.PREGNANCY: partial(
        _read_statement, PregnancyStatus.PREGNANT, PregnancyStatus.NOT_PREGNANT
    ),
    Criterion.RENAL: _read_renal,
    Criterion.INSULIN: partial(_read_statement, InsulinUse.USES, InsulinUse.DOES_NOT_USE),
    Criterion.OTHER_STUDY: _read_participation,
}


# The words around a name, in its segment


def _find_denial(name: _Name) -> Span | None:
    """Returns the closest denial before the name or, without one, the first after it."""
    before = list(DENIAL_BEFORE.finditer(name.folded, name.segment_start, name.start))
    if before:
        return before[-1].span()
    after = DENIAL_AFTER.search(name.folded, name.end, name.segment_end)
    return after.span() if after else None


def _find_only_date(name: _Name) -> Found[DateRange] | None:
    """Returns the date of the segment. With two, there is no way to know which one it is."""
    dates = list(find_dates(name.text, name.segment_start, name.segment_end))
    return dates[0] if len(dates) == 1 else None


def _build_mention[Content](
    name: _Name,
    content: Content,
    *other_words: Span,
    fact: Span | None = None,
    date: Span | None = None,
    denial: Span | None = None,
) -> Mention[Content]:
    """Goes from the first to the last word used, with the name among them."""
    own = (name.start, name.end)
    spans = [span for span in (own, *other_words, fact, date, denial) if span]
    return Mention(
        content,
        start=min(start for start, _ in spans),
        end=max(end for _, end in spans),
        fact=fact or own,
        date=date,
        denial=denial,
    )
