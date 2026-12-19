"""Authorizes a text before it is sent, with rules other than those that hid its data."""

import re
from enum import StrEnum

from trial_screening.privacy.text import Marker, RedactedText, fold

MINIMUM_DIGITS = 7

_DAY, _MONTH = r"(?:0?[1-9]|[12]\d|3[01])", r"(?:0?[1-9]|1[0-2])"
# A date is not next to more digits: "22-10-56-78" is a phone.
DATE = re.compile(
    rf"(?<!\d)(?<!\d[-./])(?:{_DAY}[-./]{_MONTH}[-./](?:\d{{4}}|\d{{2}})|\d{{4}}-{_MONTH}-{_DAY})(?![-./]?\d)"
)
# Between two digits, only spaces or a single sign, so "en 2019. 1000 mg" is two numbers. A line
# break also separates them.
_SEPARATOR = r"(?:[^\S\r\n]+|[.\-\u2010-\u2015\u2212])"
LONG_NUMBER = re.compile(rf"\d(?:{_SEPARATOR}?\d){{{MINIMUM_DIGITS - 1},}}")
PHONE_PREFIX = re.compile(r"\+\s*56")
VISIBLE_CONTACT = re.compile(
    rf"datos\s+de\s+contacto\s*:\s*(?!{'|'.join(re.escape(fold(marker)) for marker in Marker)})\S"
)


class PersonalDataKind(StrEnum):
    """What made a text look like it still has personal data."""

    AT_SIGN = "at_sign"
    LONG_NUMBER = "long_number"
    PHONE_PREFIX = "phone_prefix"
    HIDDEN_NAME = "hidden_name"
    CONTACT_BLOCK = "contact_block"


class PossiblePersonalDataError(Exception):
    """Blocks a text. It says what was found, never the text."""

    def __init__(self, kinds: tuple[PersonalDataKind, ...]) -> None:
        """Uses the kinds as the whole message."""
        super().__init__(", ".join(kinds))
        self.kinds = kinds


class AuthorizedText:
    """A text that can be sent to a model. Creating it is reviewing it, so there is no other way."""

    def __init__(self, redacted: RedactedText) -> None:
        """Raises PossiblePersonalDataError if the text may still have personal data."""
        kinds = find_personal_data(redacted.text, redacted.hidden_names)
        if kinds:
            raise PossiblePersonalDataError(kinds)
        self._text = redacted.text

    @property
    def text(self) -> str:
        """The reviewed text."""
        return self._text


def find_personal_data(text: str, hidden_names: frozenset[str]) -> tuple[PersonalDataKind, ...]:
    """Returns what looks like personal data. It does not see a name that nobody hid before."""
    folded = fold(text)
    # The bar keeps the numbers at both sides of a date apart.
    without_dates = DATE.sub("|", text)
    checks = {
        PersonalDataKind.AT_SIGN: "@" in text,
        PersonalDataKind.LONG_NUMBER: LONG_NUMBER.search(without_dates) is not None,
        PersonalDataKind.PHONE_PREFIX: PHONE_PREFIX.search(text) is not None,
        PersonalDataKind.HIDDEN_NAME: not hidden_names.isdisjoint(re.findall(r"\w+", folded)),
        PersonalDataKind.CONTACT_BLOCK: VISIBLE_CONTACT.search(folded) is not None,
    }
    return tuple(kind for kind, is_found in checks.items() if is_found)
