"""Obtains the facts of a note with keywords: the simple rule the assistant is compared with."""

import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from decimal import Decimal
from itertools import islice

from trial_screening.domain import (
    DateRange,
    DiabetesType,
    Diagnosis,
    InsulinUse,
    NoReading,
    NoteFacts,
    ParticipationStatus,
    PregnancyStatus,
    Reading,
    Readings,
    RenalStatement,
    Sex,
    StudyParticipation,
    UnknownReason,
)
from trial_screening.notes.quotes import find_sentence, quote_span
from trial_screening.notes.values import Found, find_dates, find_numbers
from trial_screening.privacy.review import AuthorizedText
from trial_screening.privacy.text import fold

# A comma or a period between two digits belongs to a number.
SEGMENT_END = re.compile(r"[;\r\n]|(?<!\d)[.,]|[.,](?!\d)")

# Every keyword is searched in the folded text, without capitals or accents.
YEARS = re.compile(r"\banos\b")
DIABETES = re.compile(r"\bdiabetes\b")
DIABETES_TYPE = re.compile(r"\btipo [12]\b")
HBA1C = re.compile(r"\b(?:hba1c|hemoglobina glicosilada)\b")
PREGNANCY = re.compile(r"\bembarazo\b")
SEVERE_RENAL_FAILURE = "insuficiencia renal grave"
RENAL = re.compile(rf"\b(?:vfg|velocidad de filtracion glomerular|{SEVERE_RENAL_FAILURE})\b")
INSULIN = re.compile(r"\binsulina\b")
MEDICATION_LIST = re.compile(r"\bmedicamentos:")
CURRENT_PARTICIPATION = "participa"
PARTICIPATION = re.compile(rf"\b(?:{CURRENT_PARTICIPATION}|participo)\b")
STUDY = re.compile(r"\bestudios?\b")
DENIAL_BEFORE = re.compile(r"\b(?:no|sin|niega)\b")
DENIAL_AFTER = re.compile(r"\bnegativ[oa]\b")

TYPE_BY_WORDS = {"tipo 1": DiabetesType.TYPE_1, "tipo 2": DiabetesType.TYPE_2}
NOT_IN_NOTE = NoReading(UnknownReason.MISSING)
DIAGNOSIS_WITHOUT_DATA = Diagnosis(DiabetesType.UNSPECIFIED, NOT_IN_NOTE)


@dataclass(frozen=True)
class Mention:
    """A keyword of the note, and the limits of the segment where its fact is looked for."""

    text: str
    folded: str
    keyword: Found[str]
    segment_start: int
    segment_end: int


def find_facts(text: AuthorizedText, sex: Sex) -> NoteFacts:
    """Returns what the keywords find about each criterion. The sex comes with the note."""
    note = text.text
    return NoteFacts(
        sex=sex,
        age=_find_age(note),
        diagnosis=_find_diagnosis(note),
        hba1c=_find_readings(note, HBA1C, _read_number),
        pregnancy=_find_readings(note, PREGNANCY, _read_pregnancy),
        renal=_find_readings(note, RENAL, _read_renal),
        insulin=_find_insulin(note),
        other_study=_find_readings(note, PARTICIPATION, _read_participation),
    )


# From the note to the mentions of a criterion


def _find_age(text: str) -> Readings[Decimal] | NoReading:
    """Reads only the first "años" of the note, because the next ones may be a duration."""
    return _gather(_read_age(mention) for mention in islice(_find_mentions(text, YEARS), 1))


def _find_diagnosis(text: str) -> Readings[Diagnosis] | NoReading:
    """Reads the mentions of diabetes. One without data counts only if no other brings any."""
    found = _find_readings(text, DIABETES, _read_diagnosis)
    if isinstance(found, NoReading):
        return found
    with_data = tuple(each for each in found.mentions if each.content != DIAGNOSIS_WITHOUT_DATA)
    return Readings(with_data) if with_data else found


def _find_insulin(text: str) -> Readings[InsulinUse] | NoReading:
    """Reads the mentions of insulin or, only if there is none, the list of medications."""
    stated = _find_readings(text, INSULIN, _read_insulin)
    if isinstance(stated, Readings):
        return stated
    return _find_readings(text, MEDICATION_LIST, _read_list_without_insulin)


def _find_readings[Content](
    text: str, keywords: re.Pattern, read: Callable[[Mention], Reading[Content] | None]
) -> Readings[Content] | NoReading:
    """Reads the fact next to every keyword of a criterion."""
    return _gather(read(mention) for mention in _find_mentions(text, keywords))


def _gather[Content](
    readings: Iterable[Reading[Content] | None],
) -> Readings[Content] | NoReading:
    """Joins the mentions that bring the fact, and reports the first one."""
    found = tuple(reading for reading in readings if reading is not None)
    return Readings(found) if found else NOT_IN_NOTE


def _find_mentions(text: str, keywords: re.Pattern) -> Iterator[Mention]:
    """Finds every keyword, in the order of the note."""
    folded = fold(text)
    for start, end in _split_segments(text):
        for keyword in _find_words(folded, keywords, start, end):
            yield Mention(text, folded, keyword, start, end)


def _split_segments(text: str) -> Iterator[tuple[int, int]]:
    """Returns the limits of each piece of text between punctuation signs."""
    start = 0
    for separator in SEGMENT_END.finditer(text):
        yield start, separator.start()
        start = separator.end()
    yield start, len(text)


def _find_words(folded: str, words: re.Pattern, start: int, end: int) -> Iterator[Found[str]]:
    """Finds every match between two positions."""
    for match in words.finditer(folded, start, end):
        yield Found(match.group(), *match.span())


# The fact next to a keyword


def _read_age(mention: Mention) -> Reading[Decimal] | None:
    """Takes the closest number before the keyword."""
    numbers = list(find_numbers(mention.text, mention.segment_start, mention.keyword.start))
    return _build_reading(mention, numbers[-1].content, numbers[-1]) if numbers else None


def _read_number(mention: Mention) -> Reading[Decimal] | None:
    """Takes the first number after the keyword."""
    number = next(find_numbers(mention.text, mention.keyword.end, mention.segment_end), None)
    return _build_reading(mention, number.content, number) if number else None


def _read_diagnosis(mention: Mention) -> Reading[Diagnosis]:
    """Takes the type and the date of diabetes. Without one of them, it says so."""
    words = _find_after(mention, DIABETES_TYPE)
    diabetes_type = TYPE_BY_WORDS[words.content] if words else DiabetesType.UNSPECIFIED
    when = _find_date(mention)
    diagnosis = Diagnosis(diabetes_type, when.content if when else NOT_IN_NOTE)
    return _build_reading(mention, diagnosis, words, when)


def _read_pregnancy(mention: Mention) -> Reading[PregnancyStatus]:
    """Reads a pregnancy, unless it is denied."""
    return _read_statement(mention, PregnancyStatus.PREGNANT, PregnancyStatus.NOT_PREGNANT)


def _read_renal(mention: Mention) -> Reading[Decimal | RenalStatement] | None:
    """Reads the filtration rate, or whether severe renal failure is stated or denied."""
    if mention.keyword.content != SEVERE_RENAL_FAILURE:
        return _read_number(mention)
    return _read_statement(mention, RenalStatement.SEVERE_FAILURE, RenalStatement.NO_SEVERE_FAILURE)


def _read_insulin(mention: Mention) -> Reading[InsulinUse]:
    """Reads a use of insulin, unless it is denied."""
    return _read_statement(mention, InsulinUse.USES, InsulinUse.DOES_NOT_USE)


def _read_list_without_insulin(mention: Mention) -> Reading[InsulinUse]:
    """Quotes the whole list, because what supports the answer is what it does not have."""
    start = mention.keyword.start
    _, end = find_sentence(mention.text, start)
    return Reading(InsulinUse.DOES_NOT_USE, (quote_span(mention.text, start, end),))


def _read_participation(mention: Mention) -> Reading[StudyParticipation] | None:
    """Reads whether the patient takes part in a study, or when they did."""
    study = _find_after(mention, STUDY)
    if study is None:
        return None
    denial = _find_denial(mention)
    if denial:
        participation = StudyParticipation(ParticipationStatus.NONE)
        return _build_reading(mention, participation, denial, study)
    if mention.keyword.content == CURRENT_PARTICIPATION:
        return _build_reading(mention, StudyParticipation(ParticipationStatus.CURRENT), study)
    when = _find_date(mention)
    participation = StudyParticipation(
        ParticipationStatus.PAST, when.content if when else NOT_IN_NOTE
    )
    return _build_reading(mention, participation, study, when)


# The words around a keyword, in its segment


def _read_statement[Content](
    mention: Mention, stated: Content, denied: Content
) -> Reading[Content]:
    """Reads a keyword that says something by itself, unless it is denied."""
    denial = _find_denial(mention)
    return _build_reading(mention, denied if denial else stated, denial)


def _find_denial(mention: Mention) -> Found[str] | None:
    """Returns the closest denial before the keyword or, without one, the first after it."""
    before = list(
        _find_words(mention.folded, DENIAL_BEFORE, mention.segment_start, mention.keyword.start)
    )
    return before[-1] if before else _find_after(mention, DENIAL_AFTER)


def _find_after(mention: Mention, words: re.Pattern) -> Found[str] | None:
    """Returns the first match after the keyword."""
    return next(_find_words(mention.folded, words, mention.keyword.end, mention.segment_end), None)


def _find_date(mention: Mention) -> Found[DateRange] | None:
    """Returns the first date after the keyword or, without one, the closest before it."""
    after = next(find_dates(mention.text, mention.keyword.end, mention.segment_end), None)
    if after:
        return after
    before = list(find_dates(mention.text, mention.segment_start, mention.keyword.start))
    return before[-1] if before else None


def _build_reading[Content](
    mention: Mention, content: Content, *used: Found | None
) -> Reading[Content]:
    """Quotes the note from the first to the last word used."""
    words = [mention.keyword, *(each for each in used if each)]
    start = min(each.start for each in words)
    end = max(each.end for each in words)
    return Reading(content, (quote_span(mention.text, start, end),))
