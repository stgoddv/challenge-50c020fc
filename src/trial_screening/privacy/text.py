"""What hiding and reviewing share: no pattern, so that one can see what the other missed."""

import unicodedata
from dataclasses import dataclass, field
from enum import StrEnum


class Marker(StrEnum):
    """What replaces each kind of personal data."""

    NAME = "[NOMBRE]"
    PHONE = "[TELEFONO]"
    EMAIL = "[CORREO]"
    RUT = "[RUT]"
    CONTACT = "[CONTACTO]"


@dataclass(frozen=True)
class RedactedText:
    """A text with markers, and the words it hid as names, which exist only in memory."""

    text: str = field(repr=False)
    hidden_names: frozenset[str] = field(repr=False)


def fold(text: str) -> str:
    """Removes capitals and accents, one character for one, so every position stays valid."""
    return "".join(unicodedata.normalize("NFD", character)[0].lower()[0] for character in text)
