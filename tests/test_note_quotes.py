"""Checks how a quote is copied from a note, and that one that is not literal is rejected."""

import unicodedata
from dataclasses import replace

import pytest

from eligibility_cases import CANDIDATE, candidate_with
from trial_screening.domain import (
    Criterion,
    DiabetesType,
    Diagnosis,
    NoReading,
    ParticipationStatus,
    Quote,
    Reading,
    Readings,
    StudyParticipation,
    UnknownReason,
)
from trial_screening.notes.quotes import (
    find_fragment,
    find_sentence,
    keep_literal_quotes,
    quote_span,
)

NOTE = (
    "Paciente mujer de 45 años. Diabetes mellitus tipo 2 diagnosticada en marzo de 2020. "
    "HbA1c 8,4 %. Test de embarazo negativo. VFG estimada 72 mL/min. No usa insulina. "
    "No participa en otros estudios clínicos."
)
UNVERIFIED = NoReading(UnknownReason.UNVERIFIED)
LITERAL = Quote("HbA1c 8,4", "HbA1c 8,4 %.")


def sentence_of(text, word):
    """Returns the sentence where a word is."""
    start, end = find_sentence(text, text.index(word))
    return text[start:end]


@pytest.mark.parametrize(
    ("text", "word", "sentence"),
    [
        ("Vive sola. No usa insulina. Camina.", "insulina", "No usa insulina."),
        ("Vive sola. La Sra. Soto usa insulina.", "insulina", "La Sra. Soto usa insulina."),
        ("Hoy HbA1c 8.4 % en ayunas. Camina.", "HbA1c", "Hoy HbA1c 8.4 % en ayunas."),
        ("Vive sola\nNo usa insulina\r\nCamina", "insulina", "No usa insulina"),
        ("Vive sola. No usa insulina", "insulina", "No usa insulina"),
        ("No usa insulina. Camina.", "No", "No usa insulina."),
    ],
)
def test_d39_a_sentence_ends_at_a_period_or_a_line_break(text, word, sentence):
    assert sentence_of(text, word) == sentence


def test_d39_a_quote_is_copied_from_the_text_with_its_sentence():
    start = NOTE.index("HbA1c")
    assert quote_span(NOTE, start, start + len("HbA1c 8,4")) == LITERAL


def test_d55_a_sentence_with_a_marker_is_left_out_of_the_quote():
    text = "Vive sola. La paciente [NOMBRE] usa insulina NPH."
    start = text.index("insulina")
    assert quote_span(text, start, start + len("insulina")) == Quote("insulina", None)


def find_copies(text, fragment):
    """Returns the pieces of the text where a fragment is."""
    return [text[start:end] for start, end in find_fragment(text, fragment)]


@pytest.mark.parametrize(
    ("fragment", "copies"),
    [
        ("HbA1c 8,4 %", ["HbA1c 8,4 %"]),
        (" HbA1c  8,4%\n", ["HbA1c 8,4 %"]),
        ('en "ayunas"', ["en «ayunas»"]),
        (unicodedata.normalize("NFD", "Participó"), ["Participó"]),
        ("LDL", ["LDL", "LDL"]),
    ],
    ids=["equal", "spaces", "quotation marks", "an accent stored apart", "twice"],
)
def test_d113_a_fragment_is_found_whatever_its_spaces_quotation_marks_or_encoding(fragment, copies):
    text = "Participó. HbA1c 8,4 % en «ayunas». LDL alto, LDL 110"
    assert find_copies(text, fragment) == copies


@pytest.mark.parametrize(
    "fragment",
    ["HbA1C 18,4 %", "HbA1c 18.4 %", "8,4 %", "HbA1c 18,", "Participo", "Particip", " ", ""],
)
def test_v1_a_fragment_that_is_not_in_the_text(fragment):
    assert find_copies("Participó. HbA1c 18,4 %.", fragment) == []


def test_r3_literal_quotes_are_accepted():
    assert keep_literal_quotes(CANDIDATE, NOTE) == CANDIDATE


@pytest.mark.parametrize(
    "quote",
    [
        pytest.param(Quote("[NOMBRE] HbA1c 8,4", None), id="in the fragment"),
        pytest.param(Quote("HbA1c 8,4", "[NOMBRE] HbA1c 8,4 %."), id="in the sentence"),
    ],
)
def test_r3_a_marker_is_rejected_even_if_the_note_already_had_it(quote):
    facts = with_hba1c_quotes(quote)
    note = NOTE.replace("HbA1c", "[NOMBRE] HbA1c")
    assert keep_literal_quotes(facts, note) == replace(facts, hba1c=UNVERIFIED)


def test_d55_a_literal_fragment_is_accepted_without_its_sentence():
    facts = with_hba1c_quotes(replace(LITERAL, full_sentence=None))
    assert keep_literal_quotes(facts, NOTE) == facts


def with_hba1c_quotes(*quotes):
    """The base candidate with one mention of the HbA1c for each quote."""
    content = CANDIDATE.hba1c.mentions[0].content
    mentions = tuple(Reading(content, (quote,)) for quote in quotes)
    return candidate_with(Criterion.HBA1C, Readings(mentions))


@pytest.mark.parametrize(
    "quotes",
    [
        pytest.param([Quote("HbA1C 8,4", "HbA1c 8,4 %.")], id="a fragment changed in one letter"),
        pytest.param([Quote("[NOMBRE] HbA1c 8,4", None)], id="a fragment with a marker"),
        pytest.param([Quote("HbA1c 8,4", "HbA1c 8,5 %.")], id="a changed sentence"),
        pytest.param([LITERAL, Quote("HbA1c 9,9", None)], id="one bad mention out of two"),
    ],
)
def test_r3_a_quote_that_is_not_in_the_note_leaves_only_its_criterion_unverified(quotes):
    facts = with_hba1c_quotes(*quotes)
    assert keep_literal_quotes(facts, NOTE) == replace(facts, hba1c=UNVERIFIED)


INVENTED = NoReading(UnknownReason.DOUBTFUL, quotes=(Quote("en 2019 o 2020", None),))


@pytest.mark.parametrize(
    ("criterion", "content"),
    [
        (Criterion.DIAGNOSIS, Diagnosis(DiabetesType.TYPE_2, INVENTED)),
        (Criterion.OTHER_STUDY, StudyParticipation(ParticipationStatus.PAST, INVENTED)),
    ],
)
def test_r3_a_quote_inside_an_unread_date_is_checked_too(criterion, content):
    literal = getattr(CANDIDATE, criterion).mentions[0].quotes
    facts = candidate_with(criterion, Readings((Reading(content, literal),)))
    assert keep_literal_quotes(facts, NOTE) == candidate_with(criterion, UNVERIFIED)


def test_r3_a_quote_of_a_criterion_without_an_answer_is_checked_too():
    facts = candidate_with(Criterion.INSULIN, INVENTED)
    assert keep_literal_quotes(facts, NOTE) == candidate_with(Criterion.INSULIN, UNVERIFIED)
