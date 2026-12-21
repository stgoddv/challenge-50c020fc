"""Asks again, about a single criterion, when the code does not recognize the words of the model.

The model is not told that it already answered. Repeating the same fact is enough to accept it, but
not to discard a patient: this module does not know what discards, and eligibility leaves that out.
"""

import json
import re
import tomllib
from collections.abc import Iterable
from functools import partial
from hashlib import sha256
from importlib import resources

from trial_screening.assistant.claims import read_claim
from trial_screening.assistant.extraction import (
    FACTS_BY_CRITERION,
    Extraction,
    InvalidAnswerError,
    build_schema,
    read_answer,
)
from trial_screening.assistant.mentions import (
    Span,
    find_name_starts,
    read_mentions,
    widen_to_segments,
)
from trial_screening.assistant.model import Question
from trial_screening.assistant.recording import (
    AskModel,
    Recording,
    RecordingError,
    RecordingProblem,
    SecondExchange,
    ask_with_retries,
)
from trial_screening.assistant.verification import adds_nothing
from trial_screening.domain import Criterion, NoReading, Reading, Readings, UnknownReason
from trial_screening.notes.quotes import find_fragment
from trial_screening.notes.values import find_numbers
from trial_screening.privacy.review import AuthorizedText
from trial_screening.privacy.text import fold

_TEXTS = tomllib.loads((resources.files(__package__) / "second-questions.toml").read_text("utf-8"))
QUESTIONS = {
    criterion: Question(f"{_TEXTS['common']}\n{_TEXTS[criterion]}", FACTS_BY_CRITERION[criterion])
    for criterion in Criterion
}
EXAMS = (Criterion.HBA1C, Criterion.RENAL)
# "VFG menor de 30" or "no llega a 30" is not a rate of 30, and the model may leave those words out.
# With its accents, because "bajó a 8,1 %" is not a limit.
LIMIT = re.compile(
    r"[<>≤≥]|\b(?:menor|mayor|menos|m[aá]s|inferior|superior|bajo|debajo|sobre|encima|entre|hasta"
    r"|no|sin)\b",
    re.IGNORECASE,
)
# "HbA1c pendiente; glicemia 8,4": what follows is about something else. "la VFG, 52" is not.
OTHER_THING = re.compile(r"[,.;\r\n]\s*[^\W\d_]")
YEARS = re.compile(r"\banos?\b")
# Their value is a word of a list, so nothing else compares it with the quote.
STATEMENTS = (Criterion.PREGNANCY, Criterion.INSULIN, Criterion.OTHER_STUDY)
MINIMUM_WORDS = 2


def compute_fingerprint() -> str:
    """Returns a fingerprint of the questions. That of the first round has the model."""
    questions = [[each.instructions, build_schema(each.facts)] for each in QUESTIONS.values()]
    return sha256(json.dumps(questions).encode()).hexdigest()


def is_current(recording: Recording) -> bool:
    """Tells whether a recording has a second round, made with the questions of today."""
    second_round = recording.second_round
    return second_round is not None and second_round.fingerprint == compute_fingerprint()


def choose_criteria(
    first: Extraction, text: AuthorizedText, unverified: Iterable[Criterion]
) -> tuple[Criterion, ...]:
    """Returns which of the unverified criteria are worth asking again."""
    return tuple(each for each in unverified if _find_open_claim(each, first, text) is not None)


def ask_again(
    ask: AskModel, note_id: str, text: AuthorizedText, criterion: Criterion
) -> SecondExchange:
    """Asks about a single criterion, with the same retries as the first time."""
    question = QUESTIONS[criterion]
    exchange = ask_with_retries(partial(ask, question=question), note_id, text, question.facts)
    return SecondExchange(**vars(exchange), criterion=criterion)


def find_repeated(
    recording: Recording,
    note_id: str,
    text: AuthorizedText,
    first: Extraction,
    unverified: Iterable[Criterion],
) -> dict[Criterion, Readings]:
    """Returns the facts that the model gave twice, with the quote of the first time."""
    repeated = {}
    for criterion in choose_criteria(first, text, unverified):
        claim = _find_open_claim(criterion, first, text)
        second = _read_second_claim(_find_exchange(recording, note_id, criterion), text)
        if second is not None and second.content == claim.content:
            repeated[criterion] = Readings((claim,))
    return repeated


def _find_exchange(recording: Recording, note_id: str, criterion: Criterion) -> SecondExchange:
    """Returns what was asked again about a criterion. Its text is the one of the first round."""
    for exchange in recording.second_round.exchanges:
        if (exchange.note_id, exchange.criterion) == (note_id, criterion):
            return exchange
    raise RecordingError(RecordingProblem.NO_SECOND_ROUND)


def _read_second_claim(exchange: SecondExchange, text: AuthorizedText) -> Reading | None:
    """Returns what the model said the second time, or None if there is nothing to compare."""
    if exchange.failure is not None:
        return None
    try:
        extraction = read_answer(exchange.answer, FACTS_BY_CRITERION[exchange.criterion])
    except InvalidAnswerError:
        return None
    return _read_whole_claim(exchange.criterion, extraction, text)


def _find_open_claim(
    criterion: Criterion, first: Extraction, text: AuthorizedText
) -> Reading | None:
    """Returns what the model said the first time, if the code reads nothing against it."""
    claim = _read_whole_claim(criterion, first, text)
    if claim is None:
        return None
    mentions = read_mentions(text.text, criterion)
    is_open = all(adds_nothing(mention.content, claim.content) for mention in mentions)
    return claim if is_open else None


def _read_whole_claim(
    criterion: Criterion, extraction: Extraction, text: AuthorizedText
) -> Reading | None:
    """Returns what the model said of a criterion, if it can be compared with another answer."""
    claim = read_claim(criterion, extraction, text)
    if isinstance(claim, NoReading):
        return None
    date = getattr(claim.content, "date", None)
    if isinstance(date, NoReading) and date.reason is not UnknownReason.MISSING:
        return None
    return claim if _shows_fact(criterion, claim, text.text) else None


def _shows_fact(criterion: Criterion, claim: Reading, note: str) -> bool:
    """Tells whether the quote may support the fact. It does not know what the quote is about."""
    fragment = claim.quotes[0].fragment
    if criterion in EXAMS:
        return _shows_exam(criterion, claim, note)
    if criterion is Criterion.AGE:
        return YEARS.search(fold(fragment)) is not None
    if criterion in STATEMENTS:
        return len(re.findall(r"\w+", fragment)) >= MINIMUM_WORDS
    return True


def _shows_exam(criterion: Criterion, claim: Reading, note: str) -> bool:
    """Tells whether the quote names the exam and has its result.

    Without a number it never does: the code always reads the words of the renal criterion.
    """
    span = next(find_fragment(note, claim.quotes[0].fragment))
    names = list(find_name_starts(note, criterion, span))
    numbers = [found.span for found in find_numbers(note, *span) if found.content == claim.content]
    return any(_is_result(note, name, number) for name in names for number in numbers)


def _is_result(note: str, name: Span, number: Span) -> bool:
    """Tells whether a number is the one of the exam next to it, and not a limit or a denial."""
    first, second = sorted((name, number))
    if OTHER_THING.search(note, first[1], second[0] + 1):
        return False
    return not LIMIT.search(note, *widen_to_segments(note, (first[0], second[1])))
