"""Checks the review on its own, with texts that nobody hid before."""

import ast
from pathlib import Path

import pytest

from trial_screening.privacy import review
from trial_screening.privacy.review import (
    AuthorizedText,
    PersonalDataKind,
    PossiblePersonalDataError,
    find_personal_data,
)
from trial_screening.privacy.text import Marker, RedactedText

NO_NAMES = frozenset()


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Correo rosa@correo.cl", PersonalDataKind.AT_SIGN),
        ("Correo rosa @ correo", PersonalDataKind.AT_SIGN),
        ("9  5550  4118", PersonalDataKind.LONG_NUMBER),
        ("9\t5550\t4118", PersonalDataKind.LONG_NUMBER),
        ("9\u20095550\u20094118", PersonalDataKind.LONG_NUMBER),
        ("+56 - 9 - 5550 - 4118", PersonalDataKind.PHONE_PREFIX),
        ("+56/9/5550/4118", PersonalDataKind.PHONE_PREFIX),
        ("+ 56 9", PersonalDataKind.PHONE_PREFIX),
        ("955504118", PersonalDataKind.LONG_NUMBER),
        ("5550 4118", PersonalDataKind.LONG_NUMBER),
        ("9 12 34 56 78", PersonalDataKind.LONG_NUMBER),
        ("9\u00a05550\u00a04118", PersonalDataKind.LONG_NUMBER),
        ("12.345.678-9", PersonalDataKind.LONG_NUMBER),
        ("12345678-k", PersonalDataKind.LONG_NUMBER),
        ("1234567", PersonalDataKind.LONG_NUMBER),
        ("12-34-5678", PersonalDataKind.LONG_NUMBER),
        ("22-10-56-78", PersonalDataKind.LONG_NUMBER),
        ("21.11.45.67", PersonalDataKind.LONG_NUMBER),
        ("78-22-10-56", PersonalDataKind.LONG_NUMBER),
        ("Datos de contacto: Eulogia", PersonalDataKind.CONTACT_BLOCK),
        ("DATOS DE CONTACTO:eulogia", PersonalDataKind.CONTACT_BLOCK),
        ("Datos  de\u00a0contacto: eulogia", PersonalDataKind.CONTACT_BLOCK),
        ("Datos de contacto: [Eulogia]", PersonalDataKind.CONTACT_BLOCK),
    ],
)
def test_r6_a_text_that_was_not_hidden_is_blocked(text, kind):
    assert find_personal_data(text, NO_NAMES) == (kind,)


def test_r6_a_phone_that_was_not_hidden_is_blocked_by_its_prefix_and_its_digits():
    kinds = (PersonalDataKind.LONG_NUMBER, PersonalDataKind.PHONE_PREFIX)
    assert find_personal_data("+56   9   5550   4118", NO_NAMES) == kinds


def test_r6_a_hidden_name_that_appears_again_is_blocked():
    kinds = find_personal_data("QUILODRÁN usa insulina", frozenset({"quilodran"}))
    assert kinds == (PersonalDataKind.HIDDEN_NAME,)


@pytest.mark.parametrize(
    "text",
    [
        "Plaquetas 250.000 y LDL 134 mg/dL.",
        "Diagnosticada en 2019. 1000 mg cada 12 horas.",
        "Diagnosticada en 2019\n1000 mg cada 12 horas.",
        "Control 12-05-2023 1000 mg.",
        "Glicemia 110 12-05-2023 1000 mg.",
        "Control 2026-11-25 y 5/1/26.",
        "Sra. [NOMBRE], [TELEFONO], [CORREO], [RUT].",
        "Datos de contacto: [CONTACTO]",
        "Datos de contacto:",
        "Solana y sol.",
    ],
)
def test_a_well_hidden_text_is_not_blocked(text):
    assert find_personal_data(text, frozenset({"sola"})) == ()


def test_no_marker_is_taken_for_personal_data():
    assert find_personal_data(" ".join(Marker), NO_NAMES) == ()


def test_r6_only_a_reviewed_text_can_be_authorized():
    assert AuthorizedText(RedactedText("Usa insulina.", NO_NAMES)).text == "Usa insulina."
    with pytest.raises(AttributeError):
        AuthorizedText("Usa insulina.")


def test_r6_an_authorized_text_cannot_be_replaced():
    authorized = AuthorizedText(RedactedText("Usa insulina.", NO_NAMES))
    with pytest.raises(AttributeError):
        authorized.text = "Otro"


def test_d69_a_blocked_text_says_why_without_showing_it():
    redacted = RedactedText("Eulogia, rosa@correo.cl, 955504118", frozenset({"eulogia"}))
    with pytest.raises(PossiblePersonalDataError) as error:
        AuthorizedText(redacted)
    assert error.value.kinds == (
        PersonalDataKind.AT_SIGN,
        PersonalDataKind.LONG_NUMBER,
        PersonalDataKind.HIDDEN_NAME,
    )
    assert str(error.value) == "at_sign, long_number, hidden_name"
    assert not error.value.__context__


def test_d69_an_authorized_text_does_not_show_its_content():
    assert "insulina" not in repr(AuthorizedText(RedactedText("Usa insulina.", NO_NAMES)))


def test_d8_the_review_does_not_use_the_rules_that_hide():
    imported = {
        node.module
        for node in ast.walk(ast.parse(Path(review.__file__).read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom) and node.module.startswith("trial_screening")
    }
    assert imported == {"trial_screening.privacy.text"}
