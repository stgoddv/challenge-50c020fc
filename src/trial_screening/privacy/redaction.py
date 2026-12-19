"""Hides names, phones, e-mails and RUT. Every layer searches the original text on its own."""

import re
from collections.abc import Iterable, Iterator
from typing import NamedTuple

from trial_screening.privacy.text import Marker, RedactedText, fold
from trial_screening.privacy.vocabulary import (
    BEFORE_A_NAME,
    COMMON_NAMES,
    DOCTOR_ABBREVIATIONS,
    MONTHS,
    NEVER_HIDDEN,
    PARTICLES,
    PHONE_LABELS,
    RELATIVES_THAT_ARE_SURNAMES,
    TITLES,
)


class Span(NamedTuple):
    """A piece of the original text to replace with a marker."""

    start: int
    end: int
    marker: Marker


def _one_of(words: Iterable[str]) -> str:
    """Returns a pattern that matches any of the words, whole."""
    return rf"(?:{'|'.join(sorted(words))})\b"


_SPACE = r"[^\S\r\n]"  # not a line break

# Formats, on the original text

_DASH = r"[-\u2010-\u2015\u2212]"
# If more digits follow, nothing is hidden: the review blocks the note, instead of a half-hidden
# number passing as safe.
_STARTS_NUMBER = r"(?<!\d)(?<!\d[ .,-])"
_ENDS_NUMBER = r"(?!\w)(?![ .-]\d)"
EMAIL = re.compile(r"[^\s@<>,;:()]+\s?@\s?[^\s@<>,;:()]+\w")
# The check digit is not validated: the notes carry invalid ones.
RUT = re.compile(
    rf"{_STARTS_NUMBER}(?:"
    rf"\d{{1,2}}([. ]?)\d{{3}}\1\d{{3}}\s?{_DASH}\s?[\dkK]"  # 12.345.678-9, 12345678-9
    r"|\d{1,2}\.\d{3}\.\d{3}[\dkK]?"  # 12.345.678
    r"|\d{7,8}[kK]"  # 12345678K. With a digit instead, it has nine and is hidden as a phone
    rf"){_ENDS_NUMBER}"
)
PHONE = re.compile(
    rf"{_STARTS_NUMBER}(?:"
    r"\+\s?56(?:[\s.()-]{0,2}\d){8,9}"  # +56 9 1234 5678, in any grouping
    r"|(?:56[ .-]?)?[2-9]([ .-]?)\d{4}\1\d{4}"  # 9 1234 5678, 912345678
    r"|\d{3}([ .-]?)\d{3}\2\d{3}"  # 912 345 678
    r"|(?:56 ?)?0?9(?: ?\d){8}"  # 9 12345678, 91234 5678, in any grouping with spaces
    rf"){_ENDS_NUMBER}"
)
# Searched in the folded text. The label allows formats that alone could be a clinical number, and
# more digits after it: they are the age or a date, which must stay visible.
LABELED_PHONE = re.compile(
    rf"(?<!\w){_one_of(PHONE_LABELS)}[\s.:]+"
    r"(?!(?:19|20)\d{2}[ .-])"  # "fono 2019-2023" is speech therapy: the review blocks it
    r"("
    r"(?:\+?\s?56[ .-]{0,2})?"
    r"(?:\(0?[2-9]\d?\)[ .-]{0,3}|0?[2-9]\d?[ .-]{1,3})?"  # area code or the 9: (45), 45-, 9
    r"(?:\d{3,4}[ .-]\d{4}|\d{3}[ -]\d{3}|0?\d{6,9})"  # 8765 4321, 234 5678, 212 345, 212345
    r")(?![\d/])(?![-.]\d)"
    # Another phone follows. With the first one hidden, the review would not see six digits alone.
    rf"(?!{_SPACE}+\d{{3}}[ -]?\d{{3}})"
)
CONTACT_BLOCK = re.compile(r"datos de contacto\s*:\s*(\S.*)", re.DOTALL)

# Names

_LETTER = r"[^\W\d_]"
WORD = re.compile(rf"(?<!\w){_LETTER}+(?!\w)")
_DOCTOR = _one_of(DOCTOR_ABBREVIATIONS)
# "DR-QUILODRAN" is a title and a name, not a compound name.
CAPITALIZED_WORD = re.compile(rf"(?<!\w)(?!(?i:{_DOCTOR})-)[A-ZÀ-ÖØ-Þ](?:['’-]?{_LETTER})+(?!\w)")
# Also across lines: a long line can be cut in the middle of a name.
BETWEEN_NAMES = re.compile(rf"(?:\s+{_one_of(PARTICLES)})*\s+", re.IGNORECASE)
# "Nieto Soto, Rosa"
BEFORE_FIRST_NAME = re.compile(r",\s+")

# A label and its name are in the same line. The next one can be an instruction, as in
# "Indicaciones de la Dra.\nSuspender insulina".
_PARTICLES = rf"(?:{_one_of(PARTICLES)}{_SPACE}+)*"
_GAP = rf"(?:{_SPACE}*:{_SPACE}*|{_SPACE}+)"
# Searched in the folded text
TITLE = re.compile(
    rf"(?<!\w)(?:{_one_of(TITLES)}(?:\.{_SPACE}*|{_SPACE}+)|nombre{_SPACE}*:{_SPACE}*){_PARTICLES}"
)
# "Dr, Quilodrán", "Dra - Quilodrán", "Dr. J.P. Quilodrán"
DOCTOR = re.compile(
    rf"(?<!\w){_DOCTOR}\.?{_SPACE}*(?:(?:,|{_DASH}){_SPACE}*)?"
    rf"(?P<initials>(?:[a-z]\.{_SPACE}*){{1,2}})?{_PARTICLES}"
)
INTRODUCTION = re.compile(rf"(?<!\w){_one_of(BEFORE_A_NAME)}{_GAP}{_PARTICLES}")
# Searched in the original text: only in lowercase is it surely the relative, and not a surname
RELATIVE_IN_LOWERCASE = re.compile(
    rf"(?<!\w){_one_of(RELATIVES_THAT_ARE_SURNAMES)}{_GAP}{_PARTICLES}"
)
MONTH_WITH_YEAR = re.compile(rf"{_one_of(MONTHS)}\s+(?:del?\s+)?\d{{4}}\b")


def redact(text: str) -> RedactedText:
    """Replaces the personal data with markers. The rest stays identical."""
    folded = fold(text)
    contact = [Span(*match.span(1), Marker.CONTACT) for match in CONTACT_BLOCK.finditer(folded)]
    names = [
        *_find_capitalized_names(text, folded),
        *_find_listed_names(folded),
    ]
    hidden_words = _collect_name_words(text, folded, names, contact)
    spans = [
        *_find_formats(text),
        *_find_labeled_phones(folded),
        *contact,
        *names,
        *_find_repeated_names(text, folded, hidden_words),
    ]
    # These are common words too: the review would block notes that are well hidden.
    reliable_words = hidden_words - MONTHS - RELATIVES_THAT_ARE_SURNAMES
    return RedactedText(_replace(text, spans), frozenset(reliable_words))


def _find_formats(text: str) -> Iterator[Span]:
    """Finds e-mails, RUT and phones by how they are written."""
    for pattern, marker in ((EMAIL, Marker.EMAIL), (RUT, Marker.RUT), (PHONE, Marker.PHONE)):
        for match in pattern.finditer(text):
            yield Span(*match.span(), marker)


def _find_labeled_phones(folded: str) -> Iterator[Span]:
    """Finds the number after "fono", "teléfono" or "celular". The label stays visible."""
    for match in LABELED_PHONE.finditer(folded):
        yield Span(*match.span(1), Marker.PHONE)


def _find_capitalized_names(text: str, folded: str) -> Iterator[Span]:
    """Finds capitalized words that go together, or one after a title, a relative or "paciente"."""
    label_ends = {
        match.end()
        for label, searched in (
            (TITLE, folded),
            (DOCTOR, folded),
            (INTRODUCTION, folded),
            (RELATIVE_IN_LOWERCASE, text),
        )
        for match in label.finditer(searched)
    }
    initials_starts = {
        match.end(): match.start("initials")
        for match in DOCTOR.finditer(folded)
        if match["initials"]
    }
    for group in _group_capitalized_words(text, folded):
        start = group[0].start()
        if len(group) > 1 or start in label_ends:
            yield Span(initials_starts.get(start, start), group[-1].end(), Marker.NAME)


def _group_capitalized_words(text: str, folded: str) -> list[list[re.Match]]:
    """Joins the capitalized words that are next to each other and could be one name."""
    groups: list[list[re.Match]] = []
    for word in CAPITALIZED_WORD.finditer(text):
        if fold(word.group()) in PARTICLES or _is_protected(folded, word):
            continue
        if groups and _continues_name(text, groups[-1], word):
            groups[-1].append(word)
        else:
            groups.append([word])
    return groups


def _continues_name(text: str, group: list[re.Match], word: re.Match) -> bool:
    """Tells whether a word belongs to the name before it, also as in "Nieto Soto, Rosa"."""
    gap = (group[-1].end(), word.start())
    if BETWEEN_NAMES.fullmatch(text, *gap):
        return True
    return len(group) > 1 and BEFORE_FIRST_NAME.fullmatch(text, *gap) is not None


def _is_protected(folded: str, word: re.Match) -> bool:
    """Tells whether a word must stay visible: relatives, denials, verbs, clinical data, dates."""
    is_date = MONTH_WITH_YEAR.match(folded, word.start()) is not None
    return is_date or folded[word.start() : word.end()] in NEVER_HIDDEN


def _find_listed_names(folded: str) -> Iterator[Span]:
    """Finds the names of the list, whatever their capitals."""
    for word in WORD.finditer(folded):
        if word.group() in COMMON_NAMES:
            yield Span(*word.span(), Marker.NAME)


def _collect_name_words(
    text: str, folded: str, names: Iterable[Span], contact: Iterable[Span]
) -> set[str]:
    """Returns each word hidden as a name, to look for it in the rest of the note."""
    in_names = [word for span in names for word in WORD.finditer(folded, span.start, span.end)]
    in_contact = [
        word
        for span in contact
        for word in WORD.finditer(folded, span.start, span.end)
        if text[word.start()].isupper()
    ]
    words = {word.group() for word in in_names + in_contact if len(word.group()) > 1}
    return words - PARTICLES - NEVER_HIDDEN


def _find_repeated_names(text: str, folded: str, hidden_words: set[str]) -> Iterator[Span]:
    """Finds the hidden words elsewhere. If also a month or a relative, only capitalized."""
    for word in WORD.finditer(folded):
        if word.group() not in hidden_words or _is_protected(folded, word):
            continue
        is_ambiguous = word.group() in MONTHS | RELATIVES_THAT_ARE_SURNAMES
        if text[word.start()].isupper() or not is_ambiguous:
            yield Span(*word.span(), Marker.NAME)


def _replace(text: str, spans: Iterable[Span]) -> str:
    """Replaces every span at once, joining those that overlap."""
    pieces, position = [], 0
    for span in _merge(spans):
        pieces += [text[position : span.start], span.marker]
        position = span.end
    return "".join([*pieces, text[position:]])


def _merge(spans: Iterable[Span]) -> list[Span]:
    """Joins overlapping spans under the marker of the longest, without losing a character."""
    merged: list[Span] = []
    for span in sorted(spans):
        if merged and span.start < merged[-1].end:
            previous = merged.pop()
            longest = max(previous, span, key=lambda candidate: candidate.end - candidate.start)
            span = Span(previous.start, max(previous.end, span.end), longest.marker)
        merged.append(span)
    return merged
