"""Asks again, about a single criterion, when the code does not recognize the words of the model.

The model is not told that it already answered. Repeating the same fact is enough to accept it, but
not to discard a patient: this module does not know what discards, and eligibility leaves that out.
"""

import json
import re
import tomllib
from collections.abc import Iterable
from decimal import Decimal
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
from trial_screening.assistant.mentions import names_criterion, read_mentions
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
from trial_screening.privacy.review import AuthorizedText

_TEXTS = tomllib.loads((resources.files(__package__) / "second-questions.toml").read_text("utf-8"))
QUESTIONS = {
    criterion: Question(f"{_TEXTS['common']}\n{_TEXTS[criterion]}", FACTS_BY_CRITERION[criterion])
    for criterion in Criterion
}
EXAMS = (Criterion.HBA1C, Criterion.RENAL)
# "VFG menor de 30" is not a rate of 30, and the model may leave the sign out of the value. With
# its accents, because "bajó a 8,1 %" is not a limit.
LIMIT = re.compile(r"[<>≤≥]|\b(?:menor|mayor|inferior|superior|bajo|sobre|entre)\b")


def compute_fingerprint() -> str:
    """Returns a fingerprint of the questions. That of the first round has the model."""
    questions = [[each.instructions, build_schema(each.facts)] for each in QUESTIONS.values()]
    return sha256(json.dumps(questions).encode()).hexdigest()


def require_second_round(recording: Recording) -> None:
    """Raises RecordingError unless the recording has the questions that are asked today."""
    second_round = recording.second_round
    if second_round is None or second_round.fingerprint != compute_fingerprint():
        raise RecordingError(RecordingProblem.NO_SECOND_ROUND)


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
    if criterion in EXAMS and not _shows_exam(criterion, claim):
        return None
    return claim


def _shows_exam(criterion: Criterion, claim: Reading) -> bool:
    """Tells whether the words name the exam, so that a glucose is never taken for an HbA1c."""
    [quote] = claim.quotes
    is_limit = isinstance(claim.content, Decimal) and LIMIT.search(quote.fragment.lower())
    return names_criterion(quote.fragment, criterion) and not is_limit
