"""Reads what the model said, checked only against the words that it copied.

Nothing here tells whether those words mean what the model says: a glucose passes as an HbA1c.
"""

from collections.abc import Callable, Iterator
from enum import StrEnum
from functools import partial

from trial_screening.assistant.extraction import (
    FACTS_BY_CRITERION,
    ExtractedFact,
    Extraction,
    FactStatus,
)
from trial_screening.assistant.verification import UNVERIFIED, keep_longest
from trial_screening.domain import (
    Criterion,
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
from trial_screening.notes.quotes import find_fragment, quote_span
from trial_screening.notes.values import Found, find_dates, find_numbers
from trial_screening.privacy.review import AuthorizedText

# Receives the value and the fragment that the model wrote.
type ReadValue[Content] = Callable[[str, str], Content | None]


def read_claims(extraction: Extraction, text: AuthorizedText, sex: Sex) -> NoteFacts:
    """Returns the facts of a note as the model said them."""
    claims = {}
    for criterion in Criterion:
        claim = read_claim(criterion, extraction, text)
        claims[criterion.value] = claim if isinstance(claim, NoReading) else Readings((claim,))
    return NoteFacts(sex=sex, **claims)


def read_claim(
    criterion: Criterion, extraction: Extraction, text: AuthorizedText
) -> Reading | NoReading:
    """Returns what the model said of a criterion, if its words are in the note and show it."""
    fact, *dates = (getattr(extraction, name) for name in FACTS_BY_CRITERION[criterion])
    claim = _read_fact(text.text, fact, READERS[criterion])
    if isinstance(claim, NoReading) or not dates:
        return claim
    if criterion is Criterion.OTHER_STUDY and claim.content is not ParticipationStatus.PAST:
        return Reading(StudyParticipation(claim.content), claim.quotes)
    date = _read_fact(text.text, *dates, _read_date)
    when, date_quotes = (date, ()) if isinstance(date, NoReading) else (date.content, date.quotes)
    build = Diagnosis if criterion is Criterion.DIAGNOSIS else StudyParticipation
    return Reading(build(claim.content, when), keep_longest(claim.quotes + date_quotes))


def _read_fact[Content](
    note: str, fact: ExtractedFact, read_value: ReadValue[Content]
) -> Reading[Content] | NoReading:
    """Returns the value of a fact with its quote, or why it has none."""
    if fact.status is FactStatus.NOT_FOUND:
        return NoReading(UnknownReason.MISSING)
    span = next(find_fragment(note, fact.fragment), None)
    if span is None:
        return UNVERIFIED
    quote = quote_span(note, *span)
    if fact.status is FactStatus.UNCLEAR:
        return NoReading(UnknownReason.DOUBTFUL, quotes=(quote,))
    content = read_value(fact.value, quote.fragment)
    return UNVERIFIED if content is None else Reading(content, (quote,))


# The value of a fact


def _read_shown[Content](
    find: Callable[[str], Iterator[Found[Content]]], value: str, fragment: str
) -> Content | None:
    """Returns the first number or date of the value, if the fragment has the same one."""
    first = next(find(value), None)
    shown = [found.content for found in find(fragment)]
    return first.content if first and first.content in shown else None


def _read_word[Word: StrEnum](words: type[Word], value: str, fragment: str) -> Word | None:
    """Returns the word of a closed list. Its fragment is not looked at: it has other words."""
    return words(value) if value in list(words) else None


def _read_renal(value: str, fragment: str) -> object:
    """Returns the words of the criterion, or the filtration rate."""
    statement = _read_word(RenalStatement, value, fragment)
    return statement or _read_shown(find_numbers, value, fragment)


_read_date = partial(_read_shown, find_dates)
READERS: dict[Criterion, ReadValue] = {
    Criterion.AGE: partial(_read_shown, find_numbers),
    Criterion.DIAGNOSIS: partial(_read_word, DiabetesType),
    Criterion.HBA1C: partial(_read_shown, find_numbers),
    Criterion.PREGNANCY: partial(_read_word, PregnancyStatus),
    Criterion.RENAL: _read_renal,
    Criterion.INSULIN: partial(_read_word, InsulinUse),
    Criterion.OTHER_STUDY: partial(_read_word, ParticipationStatus),
}
