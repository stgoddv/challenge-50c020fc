"""Accepts a fact of the model only if the code reads the same in the words that it copied.

The code never corrects the model: when they differ there is a doubt, and the fact has no reading.
"""

from collections.abc import Callable, Iterable
from dataclasses import replace

from trial_screening.assistant.extraction import ExtractedFact, Extraction, FactStatus
from trial_screening.assistant.mentions import (
    Mention,
    Span,
    find_medication_list,
    find_segments,
    read_mentions,
)
from trial_screening.domain import (
    Criterion,
    DateRange,
    DiabetesType,
    Diagnosis,
    InsulinUse,
    NoReading,
    NoteFacts,
    ParticipationStatus,
    Quote,
    Reading,
    Readings,
    Sex,
    StudyParticipation,
    UnknownReason,
)
from trial_screening.notes.quotes import find_fragment, find_sentence, quote_span
from trial_screening.notes.values import find_dates, find_numbers
from trial_screening.privacy.review import AuthorizedText

UNVERIFIED = NoReading(UnknownReason.UNVERIFIED)


def verify(extraction: Extraction, text: AuthorizedText, sex: Sex) -> NoteFacts:
    """Returns the facts that the note supports, and why each of the others has no reading."""
    note = text.text
    return NoteFacts(
        sex=sex,
        age=_verify_fact(note, Criterion.AGE, extraction.age),
        diagnosis=_verify_diagnosis(note, extraction.diabetes_type, extraction.diagnosis_date),
        hba1c=_verify_fact(note, Criterion.HBA1C, extraction.hba1c),
        pregnancy=_verify_fact(note, Criterion.PREGNANCY, extraction.pregnancy),
        renal=_verify_fact(note, Criterion.RENAL, extraction.renal),
        insulin=_verify_insulin(note, extraction.insulin),
        other_study=_verify_other_study(note, extraction.other_study, extraction.study_date),
    )


# What the model said against what the code reads


def _find_support[Content](
    text: str,
    criterion: Criterion,
    fact: ExtractedFact,
    mentions: Iterable[Mention[Content]],
    says_the_same: Callable[[Content], bool],
    is_date: bool = False,
) -> Reading[Content] | NoReading:
    """Looks for a mention that says the same, and whose fact is in the words the model copied."""
    if fact.status is FactStatus.NOT_FOUND:
        return NoReading(UnknownReason.MISSING)
    if fact.status is FactStatus.UNCLEAR:
        return _explain_doubt(text, criterion, fact.fragment, is_date)
    for fragment in find_fragment(text, fact.fragment):
        for mention in mentions:
            if _overlap(fragment, mention.fact) and says_the_same(mention.content):
                words = [each for each in (mention.fact, mention.denial) if each]
                return Reading(mention.content, (_quote(text, fragment, words),))
    return UNVERIFIED


def _explain_doubt(text: str, criterion: Criterion, copied: str, is_date: bool) -> NoReading:
    """Shows the whole segment that the model finds unclear, or only its words about a date."""
    segments = list(find_segments(text, criterion))
    for fragment in find_fragment(text, copied):
        for segment in segments:
            if _overlap(fragment, segment):
                if is_date:
                    shared = (max(fragment[0], segment[0]), min(fragment[1], segment[1]))
                    quote = _quote(text, fragment, [shared])
                else:
                    # A part of it could leave out the word that changes what it says.
                    quote = quote_span(text, *_strip(text, segment))
                return NoReading(UnknownReason.DOUBTFUL, quotes=(quote,))
    return UNVERIFIED


def _strip(text: str, span: Span) -> Span:
    """Leaves out the spaces at both ends of a piece of the text."""
    piece = text[slice(*span)]
    return span[0] + len(piece) - len(piece.lstrip()), span[0] + len(piece.rstrip())


def _quote(text: str, fragment: Span, words: list[Span]) -> Quote:
    """Copies the fragment, or the sentence of the words if it cuts one of them or goes beyond."""
    sentence = find_sentence(text, words[0][0])
    if _contains(sentence, fragment) and all(_contains(fragment, word) for word in words):
        return quote_span(text, *fragment)
    return quote_span(text, *sentence)


def _contains(outer: Span, inner: Span) -> bool:
    """Tells whether a piece of the text is inside another one."""
    return outer[0] <= inner[0] and inner[1] <= outer[1]


def _overlap(one: Span, other: Span) -> bool:
    """Tells whether two pieces of the text share any character."""
    return one[0] < other[1] and other[0] < one[1]


# Each criterion


def _verify_fact(text: str, criterion: Criterion, fact: ExtractedFact) -> Readings | NoReading:
    """Verifies a criterion that is a single fact: a word of a closed list, or a number."""
    number = next((found.content for found in find_numbers(fact.value)), None)
    mentions = read_mentions(text, criterion)
    # The model writes everything as text, and the code reads a fixed word or a number.
    support = _find_support(
        text, criterion, fact, mentions, lambda content: content in (fact.value, number)
    )
    if isinstance(support, NoReading):
        return support
    return _gather(text, support.content, support.quotes, mentions)


def _verify_insulin(text: str, fact: ExtractedFact) -> Readings[InsulinUse] | NoReading:
    """Verifies a use or a denial. A list of medications without insulin also denies it."""
    mentions = read_mentions(text, Criterion.INSULIN)
    if fact.status is FactStatus.FOUND and fact.value == InsulinUse.DOES_NOT_USE:
        medications = _find_list_without_insulin(text, fact.fragment, mentions)
        if medications:
            quotes = (quote_span(text, *medications),)
            return _gather(text, InsulinUse.DOES_NOT_USE, quotes, mentions)
    return _verify_fact(text, Criterion.INSULIN, fact)


def _find_list_without_insulin(
    text: str, copied: str, mentions: Iterable[Mention[InsulinUse]]
) -> Span | None:
    """Returns the whole list that the model copied, or a part of it, if it has no insulin."""
    for start, _ in find_fragment(text, copied):
        medications = find_medication_list(text, start)
        if medications and not any(
            _overlap(medications, (mention.start, mention.end)) for mention in mentions
        ):
            return medications
    return None


def _verify_diagnosis(
    text: str, type_fact: ExtractedFact, date_fact: ExtractedFact
) -> Readings[Diagnosis] | NoReading:
    """Verifies the type, and then its date, which may be in another sentence."""
    mentions = read_mentions(text, Criterion.DIAGNOSIS)
    support = _find_support(
        text,
        Criterion.DIAGNOSIS,
        type_fact,
        mentions,
        lambda diagnosis: diagnosis.type == type_fact.value,
    )
    if isinstance(support, NoReading):
        return support
    diabetes_type = support.content.type
    same_type = [
        mention
        for mention in mentions
        if mention.content.type in (diabetes_type, DiabetesType.UNSPECIFIED)
    ]
    when, date_quotes = _verify_date(text, Criterion.DIAGNOSIS, date_fact, same_type)
    return _gather(text, Diagnosis(diabetes_type, when), support.quotes + date_quotes, mentions)


def _verify_other_study(
    text: str, status_fact: ExtractedFact, date_fact: ExtractedFact
) -> Readings[StudyParticipation] | NoReading:
    """Verifies the participation and, only if it is past, its date."""
    mentions = read_mentions(text, Criterion.OTHER_STUDY)
    support = _find_support(
        text,
        Criterion.OTHER_STUDY,
        status_fact,
        mentions,
        lambda participation: participation.status == status_fact.value,
    )
    if isinstance(support, NoReading):
        return support
    if support.content.status is not ParticipationStatus.PAST:
        return _gather(text, support.content, support.quotes, mentions)
    when, date_quotes = _verify_date(text, Criterion.OTHER_STUDY, date_fact, mentions)
    participation = StudyParticipation(ParticipationStatus.PAST, when)
    return _gather(text, participation, support.quotes + date_quotes, mentions)


def _verify_date(
    text: str,
    criterion: Criterion,
    fact: ExtractedFact,
    mentions: Iterable[Mention[Diagnosis | StudyParticipation]],
) -> tuple[DateRange | NoReading, tuple[Quote, ...]]:
    """Returns the date with its quote, or why there is none."""
    expected = next((found.content for found in find_dates(fact.value)), None)
    # The support is searched in the words of the fact, which here are those of the date.
    dated = [replace(mention, fact=mention.date) for mention in mentions if mention.date]
    support = _find_support(
        text, criterion, fact, dated, lambda content: content.date == expected, is_date=True
    )
    if isinstance(support, NoReading):
        return support, ()
    return support.content.date, support.quotes


# The other mentions of the criterion


def _gather[Content](
    text: str, content: Content, quotes: tuple[Quote, ...], mentions: Iterable[Mention[Content]]
) -> Readings[Content]:
    """Reports the verified fact, with every mention that says something else."""
    others = (
        Reading(mention.content, (quote_span(text, mention.start, mention.end),))
        for mention in mentions
        if not _adds_nothing(mention.content, content)
    )
    return Readings((Reading(content, _keep_longest(quotes)), *others))


def _keep_longest(quotes: tuple[Quote, ...]) -> tuple[Quote, ...]:
    """Leaves out a quote that is part of another one."""
    return tuple(
        quote
        for quote in dict.fromkeys(quotes)
        if not any(
            quote.fragment != other.fragment and quote.fragment in other.fragment
            for other in quotes
        )
    )


def _adds_nothing(other: object, verified: object) -> bool:
    """Tells whether a mention repeats the verified fact, or gives less detail."""
    if isinstance(other, Diagnosis):
        is_same_fact = other.type in (verified.type, DiabetesType.UNSPECIFIED)
    elif isinstance(other, StudyParticipation):
        is_same_fact = other.status is verified.status
    else:
        return other == verified
    # A date contradicts only another date: without one, what is told is why it is missing.
    has_both_dates = isinstance(other.date, DateRange) and isinstance(verified.date, DateRange)
    return is_same_fact and (not has_both_dates or other.date == verified.date)
