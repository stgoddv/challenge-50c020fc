"""Checks the text of the report against one written by hand. All the notes are invented."""

from dataclasses import replace
from pathlib import Path

import pytest

from measurement_cases import (
    ANSWERS,
    CANDIDATE,
    MET,
    NOT_CANDIDATE,
    OTHER_RUN,
    REVIEW,
    RUN,
    TEXTS,
    UNKNOWN,
    build_run,
    expect,
    measure,
    obtain,
    write_texts,
)
from trial_screening.assistant.recording import Exchange, Recording
from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    Evaluator,
    MissingPart,
    NotApplicableReason,
    Outcome,
    Quote,
    UnknownReason,
    UnprocessedNote,
    UnprocessedReason,
    Value,
    Verification,
)
from trial_screening.measurement.measuring import (
    Condition,
    MeasurementError,
    MeasurementProblem,
)
from trial_screening.measurement.report import (
    CONDITION_NAMES,
    TITLES,
    WARNINGS,
    AnswerGroup,
    save_report,
    write_report,
)
from trial_screening.study import wording

EXPECTED_REPORT = Path(__file__).parent / "expected-report.md"
NOTE_ID = "NOTA-101"
MARKDOWN = r"*8,4* _y_ <b> ![i](x) `c` \| ~~d~~ &lt;"


def report_on(answers, *evaluations, texts=None, group=AnswerGroup.UNLABELED):
    """Returns the report of a run with these notes."""
    return write_report(group, measure(build_run(*evaluations), answers, texts))


def report_on_hba1c(evaluation, text=""):
    """Returns the report of a candidate whose HbA1c was answered in this way."""
    note = obtain(NOTE_ID, REVIEW)
    criteria = tuple(
        evaluation if each.criterion is Criterion.HBA1C else each
        for each in note.evaluation.criteria
    )
    changed = replace(note, evaluation=replace(note.evaluation, criteria=criteria))
    texts = {NOTE_ID: write_texts([NOTE_ID])[NOTE_ID] + text}
    return report_on({NOTE_ID: expect(CANDIDATE)}, changed, texts=texts)


def find_rows(report, start):
    """Returns the lines that start with a text."""
    return [line for line in report.splitlines() if line.startswith(start)]


def test_the_report_of_two_runs_is_the_one_written_by_hand():
    main, other = (
        measure(run, ANSWERS, TEXTS, number) for number, run in ((7, RUN), (8, OTHER_RUN))
    )
    expected = EXPECTED_REPORT.read_text(encoding="utf-8")
    assert write_report(AnswerGroup.UNLABELED, main, other) == expected
    assert write_report(AnswerGroup.UNLABELED, main, other) == expected


def test_a_run_alone_is_not_named_in_every_table():
    report = report_on(ANSWERS, *RUN.evaluations)
    assert "Corrida 1" not in report
    assert "Solo acierta" not in report
    assert "|  | Debe ser | Quedó |" in report
    assert "## Errores, del más grave al menos grave" in report


def test_the_report_says_which_model_answered_without_its_digest():
    run = replace(
        build_run(obtain(NOTE_ID, CANDIDATE)),
        evaluator=Evaluator.ASSISTANT,
        model="invented:1b@0123456789ab",
        recording_file="recording.json",
        verification=Verification.CODE,
    )
    exchange = Exchange(NOTE_ID, "Usa insulina.", "{}", None, 1000, 400, 6000)
    recording = Recording("invented:1b@0123456789ab", "5b1f", (exchange,))
    answers = {NOTE_ID: expect(CANDIDATE)}
    report = write_report(AnswerGroup.OWN, measure(run, answers, recording=recording))
    assert "| 1 | Asistente, invented:1b, con verificación extra | 2026" in report


def test_a_run_without_errors_says_so():
    report = report_on({NOTE_ID: expect(CANDIDATE)}, obtain(NOTE_ID, CANDIDATE))
    assert report.endswith("## Errores\n\nNo hay errores.\n")


def test_d20_our_own_cases_have_no_minimums_but_no_wrong_discard():
    answers = {"CASO-001": expect(CANDIDATE), "CASO-002": expect(REVIEW, insulin=UNKNOWN)}
    discarded = obtain("CASO-002", NOT_CANDIDATE, insulin=MET)
    report = report_on(
        answers, obtain("CASO-001", REVIEW, hba1c=UNKNOWN), discarded, group=AnswerGroup.OWN
    )
    assert report.startswith("# Medición: 2 casos propios\n")
    assert find_rows(report, "| **Resultados correctos**") == [
        "| **Resultados correctos** | — | **0 de 2** |"
    ]
    assert find_rows(report, "| Candidatos detectados") == [
        "| Candidatos detectados | — | 0 de 1 |"
    ]
    assert find_rows(report, "| «Revisar» descartados") == [
        "| «Revisar» descartados por error | 0 (meta propia) | **1 de 1, fuera del límite** |"
    ]


def report_on_30_notes(group=AnswerGroup.UNLABELED, **wrong):
    """Returns the report of 10 candidates and 20 others, where these go to review by error."""
    expected = [CANDIDATE] * 10 + [NOT_CANDIDATE] * 20
    answers = {f"NOTA-{number}": expect(each) for number, each in enumerate(expected, start=101)}
    obtained = [
        *([REVIEW] * wrong["candidates"] + [CANDIDATE] * (10 - wrong["candidates"])),
        *([REVIEW] * wrong["others"] + [NOT_CANDIDATE] * (20 - wrong["others"])),
    ]
    return report_on(answers, *map(obtain, answers, obtained), group=group)


@pytest.mark.parametrize("group", [AnswerGroup.OFFICIAL, AnswerGroup.UNLABELED])
@pytest.mark.parametrize(
    ("candidates", "others", "correct", "detected"),
    [
        pytest.param(
            1,
            2,
            "**27 de 30**",
            "9 de 10",
            id="both at the limit",
        ),
        pytest.param(
            1,
            3,
            "**26 de 30, fuera del límite**",
            "9 de 10",
            id="one right less",
        ),
        pytest.param(
            2,
            1,
            "**27 de 30**",
            "**8 de 10, fuera del límite**",
            id="one candidate less",
        ),
    ],
)
def test_u1_and_u2_accept_the_minimum_and_nothing_below(
    group, candidates, others, correct, detected
):
    report = report_on_30_notes(group, candidates=candidates, others=others)
    # The official group adds its margin after the figure.
    end = "; entre " if group is AnswerGroup.OFFICIAL else " |"
    assert f"| 27 o más (meta propia) | {correct}{end}" in report
    assert f"| 9 o más (meta propia) | {detected}{end}" in report


def test_ca1_and_u3_do_not_accept_a_single_discarded_patient():
    answers = {NOTE_ID: expect(CANDIDATE), "NOTA-102": expect(REVIEW)}
    kept = report_on(answers, obtain(NOTE_ID, CANDIDATE), obtain("NOTA-102", REVIEW))
    discarded = report_on(answers, *(obtain(note_id, NOT_CANDIDATE) for note_id in answers))
    for row in ("| Candidatos descartados", "| «Revisar» descartados"):
        assert find_rows(kept, row)[0].endswith("| 0 de 1 |")
        assert find_rows(discarded, row)[0].endswith("| **1 de 1, fuera del límite** |")


@pytest.mark.parametrize("group", AnswerGroup)
def test_only_the_notes_that_the_system_had_not_seen_have_a_margin(group):
    report = report_on_30_notes(group, candidates=0, others=0)
    has_margin = group is AnswerGroup.OFFICIAL
    assert ("Margen del 95 %" in report) == has_margin
    assert ("al menos" in report) == has_margin


def test_the_margin_is_next_to_the_right_and_the_discarded_and_rounds_to_the_careful_side():
    """Without rounding: 70.3 and 94.7 of 26, 59.6 and 98.2 of 9, and 25.9 of none of 10."""
    report = report_on_30_notes(AnswerGroup.OFFICIAL, candidates=1, others=3)
    ends = {
        "| Candidatos descartados": "| 0 de 10; hasta 26 % |",
        "| **Resultados correctos**": "| **26 de 30, fuera del límite**; entre 70 % y 95 % |",
        "| Correctas por completo": "| 26 de 30; entre 70 % y 95 % |",
        "| Candidatos detectados": "| 9 de 10; entre 59 % y 99 % |",
        "| Marcados «posible": "| 9 de 9 |",
    }
    for start, end in ends.items():
        assert find_rows(report, start)[0].endswith(end)
    assert "\nMargen del 95 %, por medir pocas notas.\n" in report


@pytest.mark.parametrize(
    ("count", "correct", "discarded"),
    [(6, "al menos 60 %", "hasta 40 %"), (30, "al menos 90 %", "hasta 10 %")],
)
def test_a_margin_never_promises_more_than_what_was_seen(count, correct, discarded):
    """Without rounding: 60.7 and 39.3 of 6, and 90.5 and 9.5 of 30."""
    answers = {f"NOTA-{number}": expect(REVIEW) for number in range(101, 101 + count)}
    evaluations = [obtain(note_id, REVIEW) for note_id in answers]
    report = report_on(answers, *evaluations, group=AnswerGroup.OFFICIAL)
    assert find_rows(report, "| **Resultados correctos**")[0].endswith(f"; {correct} |")
    assert find_rows(report, "| «Revisar» descartados")[0].endswith(f"; {discarded} |")


# The official answers cover only some of the notes of the run.

# The ten notes, and four more without an answer. Two of them failed, and one lost its id.
WIDER_RUN = build_run(
    *RUN.evaluations,
    obtain("NOTA-201", CANDIDATE),
    obtain("NOTA-202", REVIEW, hba1c=UNKNOWN),
    unprocessed=(
        *RUN.unprocessed,
        UnprocessedNote(13, "NOTA-203", UnprocessedReason.NO_MODEL_ANSWER),
        UnprocessedNote(14, None, UnprocessedReason.MALFORMED_ROW),
    ),
)


def report_officially(run):
    return write_report(AnswerGroup.OFFICIAL, measure(run, ANSWERS))


def test_the_official_report_says_whose_answers_it_uses_and_which_are_not_blind():
    report = report_officially(WIDER_RUN)
    assert report.startswith("# Medición: 10 notas con respuesta oficial\n")
    assert "La primera medición es a ciegas, salvo en NOTA-025 y NOTA-028:" in report
    assert "con estas notas se construyó el sistema" not in report


def test_the_notes_without_an_official_answer_change_no_figure_of_the_others():
    alone, wider = (report_officially(run).split("\n## ") for run in (RUN, WIDER_RUN))
    titles = ["Resultado", "Condiciones", "Esperado", "Aciertos", "Errores"]
    assert [part.split()[0].rstrip(",") for part in wider[1:]] == titles
    assert (wider[1], wider[3:]) == (alone[1], alone[3:])
    for condition in ("| CA1.", "| CA4.", "| CA5."):
        assert find_rows(wider[2], condition) == find_rows(alone[2], condition)
    assert "| **4 de 10, fuera del límite**; entre 16 % y 69 % |" in wider[1]
    assert "| Enviadas a «revisar» | Lo correcto: 2 de 10 | 3 |" in wider[1]
    assert "Los resultados son solo de las 10 notas con respuesta oficial." in wider[1]


def test_d91_the_official_report_says_on_how_many_notes_each_condition_is_checked():
    """The two processed notes add 7 and 6 quotes to the 59 of the others."""
    report = report_officially(WIDER_RUN)
    assert "| 14, 10 con respuesta esperada, de `data/notas.csv` |" in report
    assert (
        "CA1, CA4 y CA5 se comprueban en las 10 notas con respuesta oficial. CA2, CA3 y CA6 no la "
        "necesitan, y se comprueban en todas las procesadas: 11 en la corrida 1. CA3, además, en "
        "todo lo enviado al modelo, y CA6, solo en el asistente.\n"
    ) in report
    assert find_rows(report, "| CA2.")[0].endswith("| Se cumple, en 72 citas |")
    assert "en las citas de 11 notas" in find_rows(report, "| CA3.")[0]


@pytest.mark.parametrize(
    ("group", "count", "is_told"),
    [
        pytest.param(AnswerGroup.OFFICIAL, 15, True, id="one was not read"),
        pytest.param(AnswerGroup.OFFICIAL, 14, False, id="all were read"),
        pytest.param(AnswerGroup.UNLABELED, 15, False, id="only some have to be read"),
    ],
)
def test_the_official_report_says_if_the_run_did_not_read_the_whole_file(group, count, is_told):
    report = write_report(group, measure(WIDER_RUN, ANSWERS), file_note_count=count)
    told = (
        "**La corrida leyó 14 de las 15 notas del archivo.** En las demás no se comprobaron CA2, "
        "CA3 ni CA6."
    )
    assert (told in report) == is_told
    assert ("La corrida leyó" in report) == is_told


def test_a_note_that_failed_and_has_no_official_answer_is_named_apart():
    reasons = wording.UNPROCESSED_REASON_NAMES
    assert (
        "La corrida 1 no procesó otras notas, sin una respuesta con que compararlas: "
        f"NOTA-203 ({reasons[UnprocessedReason.NO_MODEL_ANSWER]}), "
        f"fila 14 ({reasons[UnprocessedReason.MALFORMED_ROW]}). "
        "No cuentan como error ni como acierto."
    ) in report_officially(WIDER_RUN)
    assert "no procesó otras notas" not in report_officially(RUN)


# What was not checked is never shown as if it held.


def test_ca1_the_candidates_that_were_not_processed_are_told_apart():
    answers = {f"NOTA-{number}": expect(CANDIDATE) for number in range(101, 111)}
    evaluations = [obtain(note_id, CANDIDATE) for note_id in list(answers)[1:]]
    report = report_on(answers, *evaluations)
    state = "| Incompleta: sin falla en 9 de 10; 1 sin comprobar |"
    assert find_rows(report, "| CA1.")[0].endswith(state)
    assert find_rows(report, "| Candidatos descartados") == [
        "| Candidatos descartados por error | 0 (requisito) | 0 de 9; 1 no procesada |"
    ]
    assert "se esperaba «posible candidato» y no se procesó\n\nNo está en la corrida." in report


def test_ca1_without_a_processed_candidate_there_are_no_cases():
    answers = {NOTE_ID: expect(CANDIDATE), "NOTA-102": expect(REVIEW, hba1c=UNKNOWN)}
    report = report_on(answers, obtain("NOTA-102", REVIEW, hba1c=UNKNOWN))
    assert find_rows(report, "| CA1.")[0].endswith("| Sin casos; 1 sin comprobar |")
    assert find_rows(report, "| Candidatos descartados")[0].endswith(
        "| Sin casos; 1 no procesada |"
    )


def test_ca1_a_discarded_candidate_weighs_more_than_one_not_processed():
    answers = {NOTE_ID: expect(CANDIDATE), "NOTA-102": expect(CANDIDATE)}
    report = report_on(answers, obtain(NOTE_ID, NOT_CANDIDATE, insulin=MET))
    state = "| **No se cumple: NOTA-101**; 1 sin comprobar |"
    assert find_rows(report, "| CA1.")[0].endswith(state)


def test_a_condition_without_cases_does_not_hold():
    report = report_on({NOTE_ID: expect(REVIEW)}, obtain(NOTE_ID, REVIEW))
    for condition in ("CA1.", "CA4.", "CA5."):
        assert find_rows(report, f"| {condition}")[0].endswith("| Sin casos |")


def test_the_notes_without_an_expected_answer_are_declared():
    report = report_on(
        {NOTE_ID: expect(CANDIDATE)},
        obtain(NOTE_ID, CANDIDATE),
        obtain("NOTA-102", CANDIDATE),
        texts=write_texts([NOTE_ID, "NOTA-102"]),
    )
    assert "| 2, 1 con respuesta esperada, de `data/notas.csv` |" in report


# What supports a wrong answer


@pytest.mark.parametrize(
    ("evaluation", "shown"),
    [
        pytest.param(
            CriterionEvaluation(
                Criterion.HBA1C,
                Value.UNKNOWN,
                (Quote("HbA1c 8", "HbA1c 8."), Quote("HbA1c 11", None)),
                UnknownReason.DOUBTFUL,
            ),
            "Dudoso: «HbA1c 8.» «HbA1c 11»",
            id="two quotes",
        ),
        pytest.param(
            CriterionEvaluation(
                Criterion.HBA1C,
                Value.UNKNOWN,
                (Quote("HbA1c 8", None),),
                UnknownReason.INCOMPLETE,
                MissingPart.EXACT_DATE,
            ),
            "Incompleto, falta la fecha precisa: «HbA1c 8»",
            id="an incomplete answer",
        ),
        pytest.param(
            CriterionEvaluation(
                Criterion.HBA1C, Value.UNKNOWN, unknown_reason=UnknownReason.UNVERIFIED
            ),
            "No se pudo verificar",
            id="no quote",
        ),
        pytest.param(
            CriterionEvaluation(Criterion.HBA1C, Value.NOT_MET, (Quote("a | b\r\nc", None),)),
            r"«a \| b c»",
            id="signs that would break the table",
        ),
        pytest.param(
            CriterionEvaluation(Criterion.HBA1C, Value.NOT_MET, (Quote(MARKDOWN, None),)),
            r"«\*8,4\* \_y\_ \<b> \!\[i](x) \`c\` \\\| \~\~d\~\~ \&lt;»",
            id="signs that Markdown would not show",
        ),
    ],
)
def test_a_wrong_answer_shows_its_reason_and_its_quotes(evaluation, shown):
    report = report_on_hba1c(evaluation, "HbA1c 8. HbA1c 11. a | b\r\nc" + MARKDOWN)
    value = wording.VALUE_NAMES[evaluation.value]
    assert find_rows(report, "| HbA1c | cumple") == [f"| HbA1c | cumple | {value} | {shown} |"]


def test_a_pregnancy_that_does_not_apply_says_why():
    answers = {NOTE_ID: expect(CANDIDATE)}
    obtained = obtain(NOTE_ID, CANDIDATE, pregnancy=Value.NOT_APPLICABLE)
    assert "| no cumple | no aplica | Es hombre |" in report_on(answers, obtained)


def test_the_reason_of_an_omission_is_told_as_what_the_system_believed():
    """The note does have the data: the system did not find it."""
    missing = CriterionEvaluation(
        Criterion.HBA1C, Value.UNKNOWN, unknown_reason=UnknownReason.MISSING
    )
    report = report_on_hba1c(missing, "HbA1c 8,4 %.")
    assert (
        "| Criterio | Se esperaba | Quedó | Cita o motivo, según el sistema |\n"
        "| --- | --- | --- | --- |\n"
        "| HbA1c | cumple | sin información | No está en la nota |\n"
    ) in report


def test_a_wrong_outcome_with_the_right_values_says_so():
    report = report_on({NOTE_ID: expect(CANDIDATE)}, obtain(NOTE_ID, REVIEW))
    assert report.endswith("quedó «revisar»\n\nLos 7 criterios son los esperados.\n")


def test_ca2_an_altered_quote_is_not_copied():
    quote = Quote("HbA1c 8,5 %", None)
    report = report_on_hba1c(CriterionEvaluation(Criterion.HBA1C, Value.NOT_MET, (quote,)))
    assert "| **No se cumple: NOTA-101 (HbA1c)** |" in report
    assert "| no cumple | cita no mostrada: no está en la nota |" in report
    assert "8,5" not in report


def test_ca3_a_quote_with_personal_data_is_not_copied():
    text = "HbA1c 8,4 %, llamar al 9 8765 4321"
    evaluation = CriterionEvaluation(Criterion.HBA1C, Value.NOT_MET, (Quote(text, None),))
    report = report_on_hba1c(evaluation, text)
    assert find_rows(report, "| CA2.")[0].endswith("| Se cumple, en 7 citas |")
    state = "| **Por mirar a mano, posible dato personal: NOTA-101 (HbA1c)**; "
    state += "falta buscar nombres con una lista hecha aparte |"
    assert find_rows(report, "| CA3.")[0].endswith(state)
    assert "| no cumple | cita no mostrada: posible dato personal |" in report
    assert "4321" not in report


# The words and the file


@pytest.mark.parametrize(
    ("names", "members"),
    [
        (CONDITION_NAMES, Condition),
        (TITLES, AnswerGroup),
        (WARNINGS, AnswerGroup),
        (wording.CRITERION_NAMES, Criterion),
        (wording.VALUE_NAMES, Value),
        (wording.OUTCOME_NAMES, Outcome),
        (wording.UNKNOWN_REASON_NAMES, UnknownReason),
        (wording.MISSING_PART_NAMES, MissingPart),
        (wording.NOT_APPLICABLE_REASON_NAMES, NotApplicableReason),
        (wording.UNPROCESSED_REASON_NAMES, UnprocessedReason),
    ],
)
def test_everything_that_can_be_shown_has_a_name(names, members):
    assert set(names) == set(members)


def test_a_report_is_saved_as_it_is(tmp_path):
    path = tmp_path / "report.md"
    save_report(path, "Ningún «dato» ≥ 30\n")
    assert path.read_bytes() == "Ningún «dato» ≥ 30\n".encode()


def test_d97_a_report_never_replaces_another(tmp_path):
    path = tmp_path / "report.md"
    path.write_text("first", encoding="utf-8")
    with pytest.raises(MeasurementError) as error:
        save_report(path, "second")
    assert error.value.problem is MeasurementProblem.REPORT_EXISTS
    assert path.read_text(encoding="utf-8") == "first"


def test_a_report_that_cannot_be_written_shows_only_a_code(tmp_path):
    with pytest.raises(MeasurementError) as error:
        save_report(tmp_path / "missing" / "report.md", "text")
    assert str(error.value) == "report_not_written"
    assert error.value.__suppress_context__
