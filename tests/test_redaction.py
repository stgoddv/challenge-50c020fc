"""Checks what is hidden and what stays visible. Every name, phone, e-mail and RUT is invented."""

from pathlib import Path

import pytest

from trial_screening.notes.reading import NoteSelection, read_official_notes
from trial_screening.privacy.redaction import redact
from trial_screening.privacy.review import AuthorizedText, PossiblePersonalDataError
from trial_screening.privacy.vocabulary import COMMON_NAMES, MONTHS, NEVER_HIDDEN
from trial_screening.study.names import MENTION_NAMES

OFFICIAL_DATA = Path(__file__).parent.parent / "data" / "official"


def check(text, expected):
    """Checks the redacted text, that it can be sent, and that hiding it again changes nothing."""
    redacted = redact(text)
    assert redacted.text == expected
    assert AuthorizedText(redacted).text == expected
    assert redact(expected).text == expected


@pytest.mark.parametrize(
    "phone",
    [
        "+56 9 5550 4118",
        "+56955504118",
        "+56-9-5550-4118",
        "+56 (9) 5550 4118",
        "+56 9 12 34 56 78",
        "+56 9 876 54321",
        "+56 45 234 5678",
        "56 9 5550 4118",
        "9 5550 4118",
        "9 55504118",
        "95550 4118",
        "09 5550 4118",
        "56 9 55504118",
        "9-5550-4118",
        "955504118",
        "2 2345 6789",
        "912 345 678",
        "9 12 34 56 78",
    ],
)
def test_r6_a_phone_is_hidden_in_every_declared_format(phone):
    check(f"Llamar al {phone}. Usa insulina.", "Llamar al [TELEFONO]. Usa insulina.")


@pytest.mark.parametrize("label", ["fono ", "Fonos: ", "TELÉFONO ", "Tel.: ", "cel. ", "Celular:"])
@pytest.mark.parametrize(
    "phone",
    [
        "212345",
        "(45) 212345",
        "45-212345",
        "063-212345",
        "45 212 345",
        "2345678",
        "(32) 234 5678",
        "32 2345678",
        "032-2345678",
        "87654321",
        "8765 4321",
        "9-87654321",
        "(9) 8765 4321",
        "0223456789",
        "+56 45 212345",
        "987654321",
    ],
)
def test_r6_a_phone_after_its_label_is_hidden_in_more_formats(label, phone):
    check(f"Dejó {label}{phone}. Usa insulina.", f"Dejó {label}[TELEFONO]. Usa insulina.")


@pytest.mark.parametrize("phone", ["9 8765 4321", "212345", "45 212345", "212 345", "2345678"])
@pytest.mark.parametrize(
    "clinical_text",
    [
        "54 años",
        "10-03-2026",
        "10.03.2026",
        "10/03/2026 control",
        "2019 diagnosticada",
        "8,4 % de HbA1c",
        "7.9 de HbA1c",
        "72 mL/min de VFG",
        "1000 mg de metformina",
    ],
)
def test_r3_what_follows_a_phone_with_its_label_stays_visible(phone, clinical_text):
    check(
        f"Paciente con fono {phone} {clinical_text}.",
        f"Paciente con fono [TELEFONO] {clinical_text}.",
    )


def test_r3_two_years_after_the_word_fono_are_not_hidden_as_a_phone():
    text = "Derivada a fono 2019-2023."
    assert redact(text).text == text


@pytest.mark.parametrize(
    "phones",
    [
        "212345 212346",
        "212345  212346",
        "212 345 212 346",
        "212345 212.346",
        "9 8765 4321 212345",
        "987654321 212-346",
        "212345-6789",
    ],
)
def test_r6_a_labeled_phone_next_to_another_number_is_blocked_instead_of_hidden_in_part(phones):
    redacted = redact(f"Fonos: {phones}. Sin insulina.")
    assert redacted.text == f"Fonos: {phones}. Sin insulina."
    with pytest.raises(PossiblePersonalDataError):
        AuthorizedText(redacted)


@pytest.mark.parametrize(
    "rut",
    [
        "12.345.678-9",
        "12345678-9",
        "12345678-k",
        "1.234.567-K",
        "12 345 678-9",
        "12.345.678 - 0",
        "12.345.678\u20130",
        "12.345.678",
        "12.345.6789",
        "12345678K",
    ],
)
def test_r6_a_rut_is_hidden_without_validating_its_check_digit(rut):
    check(f"RUT {rut}, usa insulina.", "RUT [RUT], usa insulina.")


def test_a_rut_of_nine_digits_together_is_hidden_as_a_phone():
    check("RUT 123456789.", "RUT [TELEFONO].")


@pytest.mark.parametrize("email", ["rosa.soto8@correo.cl", "r_s@correo-ficticio.cl", "rs @ b.cl"])
def test_r6_an_email_is_hidden_and_the_final_period_stays(email):
    check(f"Escribir a {email}.", "Escribir a [CORREO].")


@pytest.mark.parametrize(
    "number", ["9 5550 4118 4321", "+56 9 5550 4118 4321", "12.345.678-9 4321", "4321 9 5550 4118"]
)
def test_a_number_that_continues_is_blocked_instead_of_hidden_in_part(number):
    redacted = redact(f"Su número es {number}.")
    assert redacted.text == f"Su número es {number}."
    with pytest.raises(PossiblePersonalDataError):
        AuthorizedText(redacted)


def test_d44_everything_after_the_contact_label_is_hidden():
    check(
        "Usa insulina. Datos de contacto: rosa, 1234, Los Olmos 12.\nPreguntar por ella.",
        "Usa insulina. Datos de contacto: [CONTACTO]",
    )


@pytest.mark.parametrize("space", ["  ", "\u00a0", "\n"], ids=["two", "hard", "line break"])
def test_d44_the_contact_label_is_found_whatever_its_spaces_are(space):
    label = f"Datos{space}de{space}contacto:"
    check(f"Usa insulina. {label} eulogia quilodran", f"Usa insulina. {label} [CONTACTO]")


def test_d42_a_single_name_of_the_contact_block_is_hidden_in_the_rest_of_the_note():
    check(
        "Eulogia refiere dolor. Datos de contacto: Eulogia, fono 1234.",
        "[NOMBRE] refiere dolor. Datos de contacto: [CONTACTO]",
    )


def test_d42_the_names_of_the_contact_block_are_hidden_in_the_rest_of_the_note():
    check(
        "Quilodrán refiere dolor. DATOS DE CONTACTO: Eulogia Soto-Quilodrán, Teléfono 1234.",
        "[NOMBRE] refiere dolor. DATOS DE CONTACTO: [CONTACTO]",
    )


@pytest.mark.parametrize(
    "label",
    ["Sr. ", "Sra. ", "Sra.", "SRTA. ", "Dr ", "dra. ", "don ", "Doña ", "señora ", "Nombre: "],
)
@pytest.mark.parametrize("name", ["Eulogia", "DOLORES", "marta", "Rosa de la Fuente"])
def test_a_name_after_a_title_is_hidden_if_capitalized_or_listed(label, name):
    check(f"Control de {label}{name}, usa insulina.", f"Control de {label}[NOMBRE], usa insulina.")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("DR, QUILODRAN", "DR, [NOMBRE]"),
        ("DR- QUILODRAN", "DR- [NOMBRE]"),
        ("DR-QUILODRAN", "DR-[NOMBRE]"),
        ("Dr. – Quilodrán", "Dr. – [NOMBRE]"),
        ("Dra.,\u00a0Quilodrán", "Dra.,\u00a0[NOMBRE]"),
        ("Dra, de la Fuente", "Dra, de la [NOMBRE]"),
        ("Drs. Quilodrán", "Drs. [NOMBRE]"),
        ("Dres, Quilodrán", "Dres, [NOMBRE]"),
    ],
)
def test_r6_a_name_after_a_doctor_title_and_a_sign_is_hidden(text, expected):
    check(f"Evaluada por {text}, usa insulina.", f"Evaluada por {expected}, usa insulina.")


@pytest.mark.parametrize(
    "name", ["G. Quilodrán", "J.P. Quilodrán", "J. P. QUILODRAN", "Ñ. de la Fuente"]
)
@pytest.mark.parametrize("title", ["Dr. ", "DRA ", "Dra, "])
def test_r6_the_initials_after_a_doctor_title_are_hidden_with_the_surname(title, name):
    check(
        f"Evaluada por {title}{name}, usa insulina.", f"Evaluada por {title}[NOMBRE], usa insulina."
    )


@pytest.mark.parametrize(
    "text",
    [
        "Acude con la SRA - Ecografía normal.",
        "Evaluada por dra, sin cambios.",
        "Evaluada por DR, PACIENTE NO USA INSULINA.",
        "Evaluada por DRA. A. NO USA INSULINA.",
        "S. AUREUS negativo, V. Zoster negativo.",
        "La señora, Tranquila. La doctora: Tranquila.",
        "Indicaciones de la Dra\n- Suspender insulina.",
        "Indicaciones de la Dra -\r\nSuspender insulina.",
        "Indicaciones de la Dra. M.\nSuspender insulina.",
        "Indicaciones Dr:\nSuspender insulina.",
        "Evaluada por dra: Discontinuó insulina hace un año.",
    ],
)
def test_r3_a_sign_or_an_initial_hides_nothing_without_a_doctor_and_a_name(text):
    check(text, text)


@pytest.mark.parametrize(
    "text",
    [
        "Su doctora descartó insuficiencia renal grave.",
        "El doctor descarta embarazo. Se descarta insuficiencia renal grave.",
        "La señora jamás usó insulina.",
        "La señora abandonó la insulina.",
        "El señor finalizó un estudio.",
        "La señora gestante no usa insulina.",
        "PACIENTE JAMÁS USÓ INSULINA.",
        "La señora evita la insulina.",
    ],
)
def test_r5_a_title_without_a_name_never_hides_what_the_note_says(text):
    check(text, text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("don luis jamás usó insulina.", "don [NOMBRE] jamás usó insulina."),
        ("DR. PEREZ DESCARTA EMBARAZO.", "DR. [NOMBRE] DESCARTA EMBARAZO."),
    ],
)
def test_r5_a_denial_after_a_hidden_name_stays_visible(text, expected):
    check(text, expected)


# Written here, and not imported, so that a word removed from the vocabulary is noticed.
DENIALS = (
    "no ni sin niega nunca jamás tampoco ningún ninguna negativo descarta descartó dejó rechaza "
    "suspende suspendió"
)
VERBS = (
    "acude consulta conversa cursa evalúa indica inicia inició participa participó presenta "
    "refiere refuerzan solicita solicitan terminó tiene toma usa vive"
)


@pytest.mark.parametrize("word", f"{DENIALS} {VERBS}".split())
@pytest.mark.parametrize("introduction", ["La señora", "PACIENTE", "Rosa Soto"])
def test_d43_every_denial_and_verb_stays_visible_after_a_name_or_its_label(introduction, word):
    capitalized = word.upper()
    expected = introduction.replace("Rosa Soto", "[NOMBRE]")
    check(f"{introduction} {capitalized} INSULINA.", f"{expected} {capitalized} INSULINA.")


LINE_BREAKS = ["\n", "\r\n", "\n\n  "]


@pytest.mark.parametrize("line_break", LINE_BREAKS)
@pytest.mark.parametrize("title", ["Dra.", "Dr", "DRS.", "dres"])
def test_r5_a_doctor_title_does_not_hide_what_the_next_line_says(title, line_break):
    text = f"Indicaciones, {title}{line_break}Suspender insulina."
    check(text, text)


@pytest.mark.parametrize("line_break", LINE_BREAKS)
@pytest.mark.parametrize(
    "label",
    ["Sra.", "el señor", "don", "Doctora", "Nombre:", "Su madre", "Su hija:", "su nieto"]
    + ["Paciente", "PACIENTE:"],
)
def test_r6_a_name_in_the_line_after_any_other_label_is_hidden(label, line_break):
    check(
        f"Control, {label}{line_break}Quilodrán. Edad 54.",
        f"Control, {label}{line_break}[NOMBRE]. Edad 54.",
    )


def test_r6_a_name_split_by_a_line_break_is_hidden():
    check("Control de Eulogia\nQuilodrán.", "Control de [NOMBRE].")
    check("Control de Eulogia de\nla Fuente.", "Control de [NOMBRE].")


def test_the_particles_of_a_hidden_name_stay_visible_in_the_rest_of_the_note():
    check(
        "Sra. Rosa de la Fuente, control de diabetes de la paciente.",
        "Sra. [NOMBRE], control de diabetes de la paciente.",
    )


@pytest.mark.parametrize(
    "relative",
    [
        "Madre",
        "Mamá",
        "su papá",
        "su hija",
        "Su hermano",
        "Vecina",
        "cuidador",
        "su nieto",
        "su sobrino",
    ],
)
@pytest.mark.parametrize("name", ["Eulogia", "Rosa Soto", "Rosa de la Fuente"])
def test_d43_a_relative_stays_visible_and_its_name_does_not(relative, name):
    check(f"{relative} {name} usa insulina.", f"{relative} [NOMBRE] usa insulina.")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Su hermana, Jacinta, usa insulina.", "Su hermana, [NOMBRE], usa insulina."),
        ("La señora, Nolfa, también es diabética", "La señora, [NOMBRE], también es diabética"),
        (
            "Vive con su hijo, Eliseo, quien la acompaña.",
            "Vive con su hijo, [NOMBRE], quien la acompaña.",
        ),
        ("Acude con su esposa, Herminia.", "Acude con su esposa, [NOMBRE]."),
        (
            "su madre, Rosalía Huenchullán, insulinorrequirente",
            "su madre, [NOMBRE], insulinorrequirente",
        ),
        ("Acompañado por Jacinta, su esposa.", "Acompañado por [NOMBRE], su esposa."),
    ],
)
def test_r6_a_name_set_off_by_a_comma_is_hidden_and_its_relative_is_not(text, expected):
    check(text, expected)


@pytest.mark.parametrize(
    "text",
    [
        "Su madre, diabética, usa insulina.",
        "Su madre, Diabética tipo 2, usa insulina.",
        "Antecedentes de su padre, HTA e IAM.",
        "Su hermana, DM2 en tratamiento, vive con ella.",
        "Su esposa, Metformina 850 mg.",
        "Consulta con su hija, Control en 3 meses.",
        "Padre, Glibenclamida; madre, sana.",
        "Vive con su hijo, Camina a diario.",
        "La señora, de 63 años, no usa insulina.",
    ],
)
def test_r5_a_comma_after_a_relative_or_a_title_hides_nothing_clinical(text):
    check(text, text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Su nieto, Eliseo, usa insulina.", "Su nieto, [NOMBRE], usa insulina."),
        ("La doctora, Quilodrán, indica control.", "La doctora, [NOMBRE], indica control."),
        ("Acude con su esposa, Herminia", "Acude con su esposa, [NOMBRE]"),
        ("Acude con su esposa, Herminia\nSin dolor.", "Acude con su esposa, [NOMBRE]\nSin dolor."),
        ("Su hija ,Jacinta , no fuma.", "Su hija ,[NOMBRE] , no fuma."),
        ("Vive con Jacinta, su mamá, y sin dolor.", "Vive con [NOMBRE], su mamá, y sin dolor."),
        (
            "Su hija, Jacinta, usa insulina. JACINTA vive sola.",
            "Su hija, [NOMBRE], usa insulina. [NOMBRE] vive sola.",
        ),
    ],
)
def test_r6_a_name_set_off_by_a_comma_is_hidden_in_similar_phrases(text, expected):
    check(text, expected)


@pytest.mark.parametrize(
    "text",
    [
        "Su padre, HTA, DM2.",
        "Su madre, Ca. de mama.",
        "Usa Lantus, su esposa la inyecta.",
        "Paciente, Hipertensa, consulta por dolor.",
        "MP conservado, SRA, Ecografía, normal.",
        "La señora, Gestante, consulta por dolor.",
        "Acude con su hija, Insulinorrequirente.",
        "Acude con su hija, Insulinodependiente, por control.",
        "Acude con su hija, Dializada, por control.",
        "Vive con su hija, Insulinizada. Paciente insulinizada desde 2019.",
        "Su esposo, Hemodializado. Paciente hemodializado desde 2024.",
    ],
)
def test_r5_an_abbreviation_a_drug_or_an_exclusion_next_to_a_comma_stays_visible(text):
    check(text, text)


@pytest.mark.parametrize("label", ["Paciente:", "Su hija:", "su nieto:", "Nombre:"])
def test_a_name_next_to_the_colon_of_its_label_is_hidden(label):
    check(f"{label}Eulogia, 58 años.", f"{label}[NOMBRE], 58 años.")


def test_d43_only_a_listed_name_is_hidden_in_lowercase_after_a_relative():
    check(
        "Su madre controlada usa insulina, y su hija marta no.",
        "Su madre controlada usa insulina, y su hija [NOMBRE] no.",
    )


def test_d43_denials_and_verbs_next_to_a_name_stay_visible():
    check(
        "Refiere Rosa Soto que No Usa Insulina. SIN ROSA SOTO.",
        "Refiere [NOMBRE] que No Usa Insulina. SIN [NOMBRE].",
    )


@pytest.mark.parametrize(
    "name",
    [
        "Millaray Huenchullán",
        "Rosa Nieto",
        "Rosa Mayo",
        "Nieto Soto, Rosa",
        "Elba Quiroz de la Fuente",
        "Rosa De La Fuente",
        "Ana Soto-Vera",
        "ROSA SOTO",
        "Björn O'Higgins",
    ],
)
def test_two_capitalized_words_together_are_hidden_as_a_name(name):
    check(f"Se conversa con {name}, 58 años.", "Se conversa con [NOMBRE], 58 años.")


@pytest.mark.parametrize("name", ["Marta", "MARTA", "marta", "Inés", "ines"])
def test_d47_a_listed_name_is_hidden_alone_with_any_capitals_or_accents(name):
    check(f"Hoy {name} refiere dolor.", "Hoy [NOMBRE] refiere dolor.")


@pytest.mark.parametrize(
    "name",
    ["Muñoz", "gonzalez", "PÉREZ", "carolina muñoz", "jose gonzalez"]
    + ["tapia", "Henríquez", "NAVARRO", "marta quezada"],
)
def test_d47_a_common_surname_is_hidden_alone_or_after_a_listed_name(name):
    hidden = " ".join("[NOMBRE]" for _ in name.split())
    check(f"Se atiende a {name}, usa insulina.", f"Se atiende a {hidden}, usa insulina.")


@pytest.mark.parametrize("name", ["Eulogia", "Dolores", "Rosa Soto", "marta"])
def test_a_name_after_the_word_patient_is_hidden(name):
    check(f"Paciente {name} refiere dolor.", "Paciente [NOMBRE] refiere dolor.")


@pytest.mark.parametrize("text", ["Paciente hipertensa, sin insulina.", "PACIENTE MUJER."])
def test_a_description_after_the_word_patient_stays_visible(text):
    check(text, text)


def test_a_hidden_name_is_hidden_again_wherever_it_is_repeated():
    check(
        "Sra. Eulogia Quilodrán. EULOGIA usa insulina, y quilodran lo confirma.",
        "Sra. [NOMBRE]. [NOMBRE] usa insulina, y [NOMBRE] lo confirma.",
    )


def test_d43_a_surname_that_is_also_a_relative_does_not_hide_the_relative():
    check(
        "Paciente Rosa Nieto. Nieto refiere que su nieto usa insulina.",
        "Paciente [NOMBRE]. [NOMBRE] refiere que su nieto usa insulina.",
    )


def test_d47_a_surname_that_is_also_a_month_does_not_hide_the_dates():
    check(
        "Elena Mayo, diabetes diagnosticada en mayo de 2023. Mayo del 2024: control. Mayo.",
        "[NOMBRE], diabetes diagnosticada en mayo de 2023. Mayo del 2024: control. [NOMBRE].",
    )


@pytest.mark.parametrize(
    "text",
    [
        "Plaquetas 250.000, presión 130/80, VFG estimada 72 mL/min.",
        "Diagnosticada en 2019. 1000 mg de metformina.",
        "Control del 12-05-2023 y del 25/11/2026.",
        "Glicemia 98 2023.",
        "Evaluada por fono 2025. Fono 3 días por semana, TEL ocupado.",
        "Cel aisladas. CEL 340.000, cel 340000/mm3.",
        "Fono 10-03-2026, fono 5-11-2026.",
        "Insulina Lantus 10 UI. Insulina Glargina 20 UI.",
        "INSULINOTERAPIA BASAL DESDE 2022. Tratamiento: Insulinoterapia Basal.",
        "Paciente: Insulinoterapia desde 2022. Sin insulinoterapia previa.",
        "ANA positivo, con dolores y luz intensa.",
        "Su nieto usa insulina.",
        "Paciente Femenina de 58 años. Paciente Varón de 60 años.",
        "Metformina 850 mg, Ácido Acetilsalicílico 100 mg, Losartán 50 mg.",
        "DIABETES MELLITUS TIPO 2 DIAGNOSTICADA EN MARZO DEL AÑO 2020.",
        "Paciente DM tipo 2 desde 2019. DM II.",
        "Participa actualmente en el estudio ABC-75.",
        "PACIENTE MUJER DE 58 AÑOS. DIABETES MELLITUS TIPO 2. NO USA INSULINA NPH.",
        "Diabetes Mellitus Tipo 2 Diagnosticada En Marzo De 2020.",
        "Velocidad De Filtración Glomerular 25, Insuficiencia Renal Grave.",
        "  Dos  espacios,\n«comillas» y un salto.\r\n",
    ],
)
def test_r3_a_text_without_personal_data_stays_identical(text):
    check(text, text)


def test_d47_the_name_list_has_no_word_that_must_stay_visible():
    ordinary_words = {"rosa", "luz", "flor", "paz", "ana", "eva", "cesar", "marco", "segundo"}
    ordinary_words |= {"rojas", "flores", "fuentes", "reyes", "campos", "castillo", "cortes"}
    ordinary_words |= {"romero", "bustos", "alvarado", "medina", "moya"}
    assert len(COMMON_NAMES) > 200
    assert COMMON_NAMES.isdisjoint(NEVER_HIDDEN | MONTHS | ordinary_words)


@pytest.mark.parametrize("name", [name for names in MENTION_NAMES.values() for name in names])
def test_r5_no_name_that_the_verification_looks_for_is_hidden(name):
    """If it were, the criterion would lose what the note says, and an exclusion would pass."""
    for text in (f"BASAL {name.upper()} DESDE 2022.", f"Paciente: {name.title()} desde 2022."):
        check(text, text)


def test_d69_a_redacted_text_does_not_show_its_content():
    redacted = redact("Sra. Eulogia usa insulina.")
    assert redacted.hidden_names == {"eulogia"}
    assert "eulogia" not in repr(redacted).lower()
    assert "insulina" not in repr(redacted)


def test_the_unlabeled_official_notes_pass_with_their_clinical_text_identical():
    """Compares only counts: a failure must not show a note."""
    batch = read_official_notes(
        OFFICIAL_DATA / "notas_clinicas.csv",
        OFFICIAL_DATA / "etiquetas.csv",
        NoteSelection.UNLABELED,
    )
    label = "Datos de contacto: "
    counts = {"identical": 0, "only the contact block hidden": 0, "other": 0}
    for note in batch.notes:
        sent = AuthorizedText(redact(note.text)).text
        clinical_text, has_contact, _ = note.text.partition(label)
        if sent != clinical_text + (f"{label}[CONTACTO]" if has_contact else ""):
            counts["other"] += 1
        else:
            counts["only the contact block hidden" if has_contact else "identical"] += 1
    assert counts == {"identical": 25, "only the contact block hidden": 5, "other": 0}
