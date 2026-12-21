"""Writes a measurement as a Markdown report. It shows figures and errors, never a conclusion."""

import re
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import replace
from enum import StrEnum
from math import ceil, floor
from pathlib import Path

from trial_screening.domain import (
    Criterion,
    CriterionEvaluation,
    Evaluator,
    Outcome,
    Quote,
    Run,
    Value,
)
from trial_screening.measurement.checks import Finding, TextPlace
from trial_screening.measurement.estimates import compute_percentile, compute_rate_interval
from trial_screening.measurement.measuring import (
    MAXIMUM_DISCARDED_CANDIDATES,
    MAXIMUM_DISCARDED_REVIEWS,
    MINIMUM_CORRECT,
    MINIMUM_DETECTED,
    Check,
    Condition,
    Measurement,
    MeasurementError,
    MeasurementProblem,
    NoteComparison,
    ValueMistake,
    count_correct_values,
    count_fully_correct,
    count_outcomes,
    count_unverified,
    count_value_errors,
    find_only_correct,
    find_unstable,
    sort_errors,
)
from trial_screening.study.wording import (
    CRITERION_NAMES,
    EVALUATOR_NAMES,
    OUTCOME_NAMES,
    UNPROCESSED_REASON_NAMES,
    VALUE_NAMES,
    VERIFICATION_NAMES,
    explain_no_answer,
    name_criterion,
)

VERSION_LENGTH = 12
NO_CASES = "Sin casos"
NO_MODEL = "Sin modelo"
# With fewer, the p95 is almost the maximum.
MINIMUM_NOTES_FOR_P95 = 60
PERCENTILE_NAMES = {50: "mediana", 95: "95 % de las notas, hasta", 100: "máximo"}
MARKDOWN_SIGN = re.compile(r"[\\`*_<!\[|~&]")

CONDITION_NAMES = {
    Condition.CANDIDATES_KEPT: "CA1. Ningún candidato queda como «no candidato»",
    Condition.LITERAL_QUOTES: "CA2. Toda cita está tal cual en su nota",
    Condition.NO_PERSONAL_DATA: "CA3. Ningún dato personal a la vista",
    Condition.MISSING_HBA1C: (
        "CA4. Sin HbA1c, queda sin información y, si nada más lo descarta, en «revisar»"
    ),
    Condition.INSULIN_USE: "CA5. Con uso de insulina, queda «no candidato»",
    Condition.ALERTS: (
        "CA6. Cada posible candidato y cada «revisar» tiene un aviso de 60 palabras o menos, "
        "que dice qué se cumple y qué falta, y nadie más tiene uno. "
        "Sus datos personales se miran en CA3"
    ),
}

TEXT_PLACE_NAMES = {
    TextPlace.ALERT: "el aviso",
    TextPlace.SENT: "lo enviado al modelo",
    TextPlace.ANSWER: "la respuesta del modelo",
    TextPlace.WITHDRAWN: "retirada de la grabación por un dato personal",
}


MISTAKE_NAMES = {
    ValueMistake.INVENTED: ("inventado", "inventados"),
    ValueMistake.OMITTED: ("omitido", "omitidos"),
    ValueMistake.MISREAD: ("mal leído", "mal leídos"),
    ValueMistake.UNPROCESSED: ("no procesado", "no procesados"),
}

# Receives a count and its total, and returns how far the real rate could be, as text.
type Margin = Callable[[int, int], str]


class AnswerGroup(StrEnum):
    """Where the expected answers come from. It changes the title, the warning and the minimums."""

    OFFICIAL = "official"
    UNLABELED = "unlabeled"
    OWN = "own"


TITLES = {
    AnswerGroup.OFFICIAL: "notas con respuesta oficial",
    AnswerGroup.UNLABELED: "notas sin etiqueta oficial",
    AnswerGroup.OWN: "casos propios",
}
WARNINGS = {
    AnswerGroup.OFFICIAL: (
        "Estas respuestas no se usaron para construir el sistema. La primera medición es a ciegas, "
        "salvo en NOTA-025 y NOTA-028: `ejemplos_aceptacion.json`, que viene con las notas, "
        "publica parte de su respuesta. Si después se corrige algo, las siguientes ya no lo son."
    ),
    AnswerGroup.UNLABELED: (
        "Las respuestas esperadas son nuestras, y con estas notas se construyó el sistema. "
        "Sirve para encontrar errores, no para decir cuánto acierta."
    ),
    AnswerGroup.OWN: (
        "Son notas difíciles que escribimos nosotros, con su respuesta. "
        "Sirven para encontrar errores, no para decir cuánto acierta el sistema."
    ),
}


def write_report(
    group: AnswerGroup,
    main: Measurement,
    other: Measurement | None = None,
    repetitions: Mapping[int, Run] | None = None,
    *,
    file_note_count: int | None = None,
    measuring_version: str | None = None,
) -> str:
    """Returns the report of a run, next to another one and with its repetitions if given.

    The notes of the file matter only for the official group, whose run has to read all of them.
    """
    if other is not None:
        # Both used the same list, but only the assistant tells where something was hidden.
        other = replace(other, unlisted=main.unlisted)
    measurements = (main,) if other is None else (main, other)
    sections = (
        _write_introduction(group, measurements, file_note_count),
        *warn_of_other_version(main.run, measuring_version),
        _write_results(group, measurements),
        *([_write_repetitions(group, main, repetitions)] if repetitions else []),
        _write_conditions(group, measurements),
        _write_outcomes(measurements),
        _write_criteria(measurements),
        *([_write_model(group, main)] if main.exchanges else []),
        _write_errors(main, is_alone=other is None),
    )
    return "\n\n".join(sections) + "\n"


def save_report(path: Path, report: str) -> None:
    """Saves a report in a new file. It never replaces another one."""
    try:
        with path.open("x", encoding="utf-8", newline="\n") as file:
            file.write(report)
    except FileExistsError:
        raise MeasurementError(MeasurementProblem.REPORT_EXISTS) from None
    except OSError:
        # The original error repeats the path.
        raise MeasurementError(MeasurementProblem.REPORT_NOT_WRITTEN) from None


# What was measured


def _write_introduction(
    group: AnswerGroup, measurements: Sequence[Measurement], file_note_count: int | None
) -> str:
    """Says what is compared, what it is good for and which runs were measured."""
    comparisons = measurements[0].comparisons
    expected = Counter(comparison.expected.outcome for comparison in comparisons)
    return "\n\n".join(
        (
            f"# Medición: {len(comparisons)} {TITLES[group]}",
            "Compara lo que respondió el sistema con la respuesta esperada de cada nota. "
            f"Posibles candidatos: {expected[Outcome.CANDIDATE]}. "
            f"No candidatos: {expected[Outcome.NOT_CANDIDATE]}. "
            f"Por revisar: {expected[Outcome.REVIEW]}.",
            f"> {WARNINGS[group]}",
            *_explain_keyword_rule(measurements),
            write_table(
                ("Corrida", "Quién respondió", "Fecha", "Versión del código", "Notas"),
                [_describe_run(measurement) for measurement in measurements],
            ),
            *(
                (
                    *_warn_of_notes_not_read(measurements[0].run, file_note_count),
                    *_list_failed_without_answer(measurements),
                )
                if group is AnswerGroup.OFFICIAL
                else ()
            ),
        )
    )


def warn_of_other_version(run: Run, measuring_version: str | None) -> Iterator[str]:
    """Says that the code changed after the run, if it did: the figures may come from the change."""
    if measuring_version not in (None, run.version):
        yield (
            "**Se midió con otra versión del código:** "
            f"{measuring_version[:VERSION_LENGTH]}, y no con la de la corrida."
        )


def _count_read_notes(run: Run) -> int:
    """Returns how many notes a run read, whether they were processed or not."""
    return len(run.evaluations) + len(run.unprocessed)


def _warn_of_notes_not_read(run: Run, file_note_count: int | None) -> Iterator[str]:
    """Says that the run left out notes of its file, if it did: some conditions are of them all."""
    note_count = _count_read_notes(run)
    if file_note_count is not None and note_count < file_note_count:
        yield (
            f"**La corrida leyó {note_count} de las {file_note_count} notas del archivo.** "
            "En las demás no se comprobaron CA2, CA3 ni CA6."
        )


def _list_failed_without_answer(measurements: Iterable[Measurement]) -> Iterator[str]:
    """Names the notes of each run that failed and are not among the errors, for lack of answer."""
    for measurement in measurements:
        compared = {comparison.note_id for comparison in measurement.comparisons}
        failed = [
            f"{note.note_id or f'fila {note.row_number}'} ({UNPROCESSED_REASON_NAMES[note.reason]})"
            for note in measurement.run.unprocessed
            if note.note_id not in compared
        ]
        if failed:
            yield (
                f"La corrida {measurement.run_id} no procesó otras notas, sin una respuesta con "
                f"que compararlas: {', '.join(failed)}. No cuentan como error ni como acierto."
            )


def _explain_keyword_rule(measurements: Sequence[Measurement]) -> Iterator[str]:
    """Says what the keyword rule is, if it is in the report."""
    if any(each.run.evaluator is Evaluator.KEYWORD_RULE for each in measurements):
        text = "La regla simple busca palabras clave en la nota, sin un modelo de lenguaje."
        is_compared = len(measurements) > 1
        yield f"{text} Es la base contra la que se compara." if is_compared else text


def _describe_run(measurement: Measurement) -> tuple[str, ...]:
    """Returns what identifies a run."""
    run = measurement.run
    note_count = _count_read_notes(run)
    answered = sum(
        comparison.obtained is not None or comparison.unprocessed_reason is not None
        for comparison in measurement.comparisons
    )
    with_answer = "" if answered == note_count else f", {answered} con respuesta esperada"
    return (
        str(measurement.run_id),
        describe_evaluator(run),
        # When it was evaluated, not today: measuring again has to give the same report.
        f"{run.started_at:%Y-%m-%d %H:%M} UTC",
        run.version[:VERSION_LENGTH],
        f"{note_count}{with_answer}, de `{run.source_file}`",
    )


def describe_evaluator(run: Run) -> str:
    """Returns who answered. If it was a model, also its name and how its facts were confirmed."""
    name = EVALUATOR_NAMES[run.evaluator].capitalize()
    if run.model is None:
        return name
    # Its digest says nothing to who reads the report.
    return f"{name}, {run.model.partition('@')[0]}, {VERIFICATION_NAMES[run.verification]}"


def _name_columns(measurements: Sequence[Measurement], alone: str) -> list[str]:
    """Returns the title of the column of each run. A run alone does not need its number."""
    if len(measurements) == 1:
        return [alone]
    return [_name_run(measurement) for measurement in measurements]


def _name_run(measurement: Measurement) -> str:
    """Returns the number of a run and who answered."""
    return f"Corrida {measurement.run_id}, {EVALUATOR_NAMES[measurement.run.evaluator]}"


# Results


def _write_results(group: AnswerGroup, measurements: Sequence[Measurement]) -> str:
    """Shows the main figures, with the discarded candidates first."""
    # The minimums are for a group of 30 notes with 10 candidates.
    has_minimums = group is not AnswerGroup.OWN
    is_official = group is AnswerGroup.OFFICIAL
    minimum_correct = MINIMUM_CORRECT if has_minimums else 0
    minimum_detected = MINIMUM_DETECTED if has_minimums else 0
    note_count = len(measurements[0].comparisons)
    reviews = count_expected(Outcome.REVIEW, count_outcomes(measurements[0].comparisons))
    right_reviews = f"{reviews} de {note_count}" if is_official else f"{reviews}"
    names_and_limits = (
        ("Candidatos descartados por error", f"{MAXIMUM_DISCARDED_CANDIDATES} (requisito)"),
        ("**Resultados correctos**", _describe_minimum(minimum_correct)),
        ("Correctas por completo, con los 7 criterios", "—"),
        ("«Revisar» descartados por error", f"{MAXIMUM_DISCARDED_REVIEWS} (meta propia)"),
        ("Candidatos detectados", _describe_minimum(minimum_detected)),
        ("Marcados «posible candidato» que sí lo eran", "—"),
        ("Enviadas a «revisar»", f"Lo correcto: {right_reviews}"),
    )
    # A margin estimates how the system does with notes it has not seen, and it was built with the
    # ones of the other groups.
    margin = _describe_margin if is_official else _omit_margin
    figures_by_run = [
        _list_figures(measurement, minimum_correct, minimum_detected, margin)
        for measurement in measurements
    ]
    rows = [
        (*name_and_limit, *figures)
        for name_and_limit, *figures in zip(names_and_limits, *figures_by_run, strict=True)
    ]
    # Only the main run can be of the assistant.
    if measurements[0].exchanges:
        rows.append(_write_time(group, measurements))
    columns = ("", "Debe ser", *_name_columns(measurements, "Quedó"))
    parts = ["## Resultado", write_table(columns, rows)]
    if is_official:
        parts.append(f"Los resultados son solo de las {note_count} notas con respuesta oficial.")
        parts.append("Margen del 95 %, por medir pocas notas.")
    if len(measurements) > 1:
        parts.append(_write_only_correct(*measurements))
    return "\n\n".join(parts)


def _list_figures(
    measurement: Measurement, minimum_correct: int, minimum_detected: int, margin: Margin
) -> tuple[str, ...]:
    """Returns the column of a run, in the order of the rows of the table."""
    counts = count_outcomes(measurement.comparisons)
    return (
        _describe_discarded(Outcome.CANDIDATE, MAXIMUM_DISCARDED_CANDIDATES, margin, counts),
        _describe_correct(minimum_correct, margin, counts),
        _describe_fully_correct(margin, measurement),
        _describe_discarded(Outcome.REVIEW, MAXIMUM_DISCARDED_REVIEWS, margin, counts),
        _describe_detected(minimum_detected, margin, counts),
        _describe_right_candidates(counts),
        str(count_obtained(Outcome.REVIEW, counts)),
    )


def _describe_minimum(minimum: int) -> str:
    """Returns a minimum of ours, if there is one."""
    return f"{minimum} o más (meta propia)" if minimum else "—"


def _describe_discarded(expected: Outcome, maximum: int, margin: Margin, counts: Counter) -> str:
    """Returns how many notes that should not be discarded were, out of the processed ones."""
    discarded, unprocessed = counts[expected, Outcome.NOT_CANDIDATE], counts[expected, None]
    processed = count_expected(expected, counts) - unprocessed
    text = NO_CASES
    if processed:
        shown = _mark(f"{discarded} de {processed}", discarded <= maximum)
        text = shown + margin(discarded, processed)
    note = f"; {_count(unprocessed, 'no procesada', 'no procesadas')}" if unprocessed else ""
    return text + note


def _describe_correct(minimum: int, margin: Margin, counts: Counter) -> str:
    """Returns how many notes have the expected outcome, always in bold."""
    correct = sum(counts[outcome, outcome] for outcome in Outcome)
    text = f"{correct} de {counts.total()}"
    shown = f"**{text}**" if correct >= minimum else _mark(text, is_within_limit=False)
    return shown + margin(correct, counts.total())


def _describe_fully_correct(margin: Margin, measurement: Measurement) -> str:
    """Returns how many notes have nothing wrong: an outcome can be right for a wrong reason."""
    correct, total = (
        count_fully_correct(measurement.comparisons),
        len(measurement.comparisons),
    )
    return f"{correct} de {total}{margin(correct, total)}"


def _describe_detected(minimum: int, margin: Margin, counts: Counter) -> str:
    """Returns how many candidates were recognized as such."""
    detected = counts[Outcome.CANDIDATE, Outcome.CANDIDATE]
    candidates = count_expected(Outcome.CANDIDATE, counts)
    return _mark(f"{detected} de {candidates}", detected >= minimum) + margin(detected, candidates)


def _describe_margin(successes: int, total: int) -> str:
    """Returns the real rates that are compatible with a count. Rounding never narrows them."""
    if not total:
        return ""
    lowest, highest = compute_rate_interval(successes, total)
    low, high = f"{floor(lowest * 100)} %", f"{ceil(highest * 100)} %"
    if successes == 0:
        return f"; hasta {high}"
    return f"; al menos {low}" if successes == total else f"; entre {low} y {high}"


def _omit_margin(successes: int, total: int) -> str:
    """Returns nothing, for the groups where a margin would not mean anything."""
    return ""


def _describe_right_candidates(counts: Counter) -> str:
    """Returns how many of the notes marked as a candidate are one."""
    marked = count_obtained(Outcome.CANDIDATE, counts)
    return f"{counts[Outcome.CANDIDATE, Outcome.CANDIDATE]} de {marked}" if marked else NO_CASES


def count_expected(outcome: Outcome, counts: Counter) -> int:
    """Adds a row of the table: the notes that should have an outcome."""
    return sum(count for (expected, _), count in counts.items() if expected is outcome)


def count_obtained(outcome: Outcome | None, counts: Counter) -> int:
    """Adds a column of the table: the notes that were given an outcome or, with None, none."""
    return sum(count for (_, obtained), count in counts.items() if obtained is outcome)


def _write_only_correct(main: Measurement, other: Measurement) -> str:
    """Names the notes that only one of the two runs gets right."""
    pairs = ((main, other), (other, main))
    return " ".join(
        f"Solo acierta la corrida {one.run_id}: "
        f"{', '.join(find_only_correct(one, another)) or 'ninguna nota'}."
        for one, another in pairs
    )


def _write_repetitions(
    group: AnswerGroup, main: Measurement, repetitions: Mapping[int, Run]
) -> str:
    """Says in how many notes the outcome is the same every time, and what the others gave."""
    note_count, unstable = len(main.comparisons), find_unstable(main, repetitions.values())
    *first, last = (main.run_id, *repetitions)
    changes = ", ".join(
        f"{note_id} ({', '.join(map(_name_outcome, outcomes))})"
        for note_id, outcomes in unstable.items()
    )
    return (
        f"Mismo resultado en las corridas {', '.join(map(str, first))} y {last}: "
        f"{note_count - len(unstable)} de {note_count} {TITLES[group]}."
        + (f" Cambian o no se procesaron: {changes}." if changes else "")
    )


def _name_outcome(outcome: Outcome | None) -> str:
    """Returns the name of an outcome, also when there is none."""
    return OUTCOME_NAMES[outcome] if outcome else "no procesada"


# The model


def _write_time(group: AnswerGroup, measurements: Sequence[Measurement]) -> tuple[str, ...]:
    """Returns the row with how long the model took. An average would hide the slow first note."""
    note_count = len(measurements[0].exchanges)
    has_enough_notes = note_count >= MINIMUM_NOTES_FOR_P95
    # It is of more notes than the rest of its table.
    scope = f", de las {note_count} enviadas al modelo" if group is AnswerGroup.OFFICIAL else ""
    percents = (50, 95, 100) if has_enough_notes else (50, 100)
    names = " / ".join(PERCENTILE_NAMES[percent] for percent in percents)
    cells = (describe_time(measurement, percents) for measurement in measurements)
    return (f"Tiempo por nota, en segundos{scope} ({names})", "—", *cells)


def describe_time(measurement: Measurement, percents: Sequence[int]) -> str:
    """Returns these percentiles of the time of a note, in seconds."""
    if not measurement.exchanges:
        return NO_MODEL
    durations = [each.duration_ms for each in measurement.exchanges]
    chosen = (compute_percentile(durations, percent) for percent in percents)
    return " / ".join(f"{duration / 1000:.1f}" for duration in chosen).replace(".", ",")


def _write_model(group: AnswerGroup, measurement: Measurement) -> str:
    """Shows what a model costs, and how many criteria were lost because it was not believed."""
    exchanges = measurement.exchanges
    scope = f", en las {len(exchanges)} notas enviadas" if group is AnswerGroup.OFFICIAL else ""
    sent, written = (
        f"{compute_percentile(tokens, 50):,}".replace(",", ".")
        for tokens in (
            [each.input_tokens for each in exchanges],
            [each.output_tokens for each in exchanges],
        )
    )
    seconds = sum(each.duration_ms for each in exchanges) / 1000
    return (
        f"## El modelo{scope}\n\n"
        f"- Tokens por nota (mediana): {sent} de entrada y {written} de salida. "
        f"Tiempo total: {seconds:.0f} s.\n"
        f"- La verificación {_describe_unverified(measurement.run)}"
    )


def _describe_unverified(run: Run) -> str:
    """Returns how many criteria lost their answer in the verification, without judging it."""
    counts, note_count = count_unverified(run)
    if not counts:
        return "no rechazó ningún dato que dejara un criterio sin información."
    detail = ", ".join(
        f"{CRITERION_NAMES[each]} {counts[each]}" for each in Criterion if counts[each]
    )
    return (
        f"no aceptó el dato del modelo en {_count(counts.total(), 'criterio', 'criterios')} de "
        f"{_count(note_count, 'nota', 'notas')} ({detail}), y quedaron sin información. Esta "
        "cifra no dice si hizo bien: el modelo pudo haberlo leído mal o bien."
    )


# Conditions


def _write_conditions(group: AnswerGroup, measurements: Sequence[Measurement]) -> str:
    """Shows whether each condition holds, on how many cases, and where it fails."""
    rows = [
        (CONDITION_NAMES[checks[0].condition], *map(_describe_check, checks, measurements))
        for checks in zip(*(measurement.checks for measurement in measurements), strict=True)
    ]
    return "\n\n".join(
        (
            "## Condiciones obligatorias",
            "CA es un criterio de aceptación de los requisitos. "
            "Si uno no se cumple, el sistema no se acepta.",
            *([_explain_checked_notes(measurements)] if group is AnswerGroup.OFFICIAL else []),
            write_table(("Condición", *_name_columns(measurements, "Estado")), rows),
        )
    )


def _explain_checked_notes(measurements: Sequence[Measurement]) -> str:
    """Says which conditions need an answer, and on how many notes the others were checked."""
    processed = " y ".join(
        f"{len(each.run.evaluations)} en la corrida {each.run_id}" for each in measurements
    )
    return (
        f"CA1, CA4 y CA5 se comprueban en las {len(measurements[0].comparisons)} notas con "
        "respuesta oficial. CA2, CA3 y CA6 no la necesitan, y se comprueban en todas las "
        f"procesadas: {processed}. CA3, además, en todo lo enviado al modelo, y CA6, solo en el "
        "asistente."
    )


def _describe_check(check: Check, measurement: Measurement) -> str:
    """Returns the state of a condition. What was not checked never counts as met."""
    unchecked = 0
    if check.condition is Condition.CANDIDATES_KEPT:
        unchecked = count_outcomes(measurement.comparisons)[Outcome.CANDIDATE, None]
    note = f"; {unchecked} sin comprobar" if unchecked else ""

    # A pattern cannot tell a phone from a date, nor a surname from a word: a person decides.
    problems = [
        f"**{problem}: {', '.join(map(_describe_place, places))}**"
        for problem, places in (
            ("No se cumple", check.failures),
            ("Por mirar a mano, posible dato personal", check.doubts),
        )
        if places
    ]
    if problems:
        if check.condition is Condition.NO_PERSONAL_DATA and (
            missing := _describe_missing_search(measurement)
        ):
            # Otherwise, whoever rules out the doubts would take the condition as met.
            problems.append(missing)
        return "; ".join(problems) + note
    if not check.cases:
        return NO_CASES + note
    if unchecked:
        return f"Incompleta: sin falla en {check.cases} de {check.cases + unchecked}{note}"
    if check.condition is Condition.NO_PERSONAL_DATA:
        return _describe_no_personal_data(check.cases, measurement)
    words = ("cita", "citas") if check.condition is Condition.LITERAL_QUOTES else ("nota", "notas")
    return f"Se cumple, en {_count(check.cases, *words)}"


def _describe_missing_search(measurement: Measurement) -> str:
    """Says what still has to be listed, or nothing if the list is there and has every note."""
    if measurement.personal_data is None:
        return "falta buscar nombres con una lista hecha aparte"
    if measurement.unlisted:
        return f"se ocultó algo en {', '.join(measurement.unlisted)}, y no está en la lista"
    return ""


def _describe_no_personal_data(note_count: int, measurement: Measurement) -> str:
    """Says what was searched. The patterns do not see names, so they are never enough."""
    places = [f"en las citas de {_count(note_count, 'nota', 'notas')}"]
    if measurement.has_alerts:
        places.append("en sus avisos")
    if measurement.exchanges:
        places.append("en lo enviado al modelo ni en sus respuestas")
    seen, missing = ", ".join(places), _describe_missing_search(measurement)
    if measurement.personal_data is None:
        return f"Pendiente: no se ven correos, teléfonos ni RUT {seen}, y {missing}"
    if missing:
        return f"Incompleta: {missing}"
    listed = measurement.personal_data.values()
    data = _count(sum(map(len, listed)), "dato", "datos")
    notes = _count(len(listed), "nota", "notas")
    return (
        f"Se cumple: no se ven correos, teléfonos ni RUT {seen}. "
        f"Tampoco lo de una lista hecha aparte: {data}, de {notes}"
    )


def _describe_place(finding: Finding) -> str:
    """Returns the note of a finding and, if it has one, its criterion or where its text is."""
    if finding.place is None:
        return finding.note_id
    return f"{finding.note_id} ({(CRITERION_NAMES | TEXT_PLACE_NAMES)[finding.place]})"


# Tables of expected and obtained


def _write_outcomes(measurements: Sequence[Measurement]) -> str:
    """Shows, for each run, what every kind of patient ended up as."""
    parts = [
        "## Esperado y obtenido",
        "Cada fila es lo que se esperaba, y cada columna, lo que respondió el sistema.",
    ]
    for measurement in measurements:
        if len(measurements) > 1:
            parts.append(f"{_name_run(measurement)}:")
        parts.append(_write_outcome_table(count_outcomes(measurement.comparisons)))
    return "\n\n".join(parts)


def _write_outcome_table(counts: Counter) -> str:
    """Returns the table of a run, with its own column for the notes it did not process."""
    names = [OUTCOME_NAMES[outcome].capitalize() for outcome in Outcome]
    return write_table(
        ("Se esperaba", *names, "No procesada"),
        [
            (name, *(str(counts[expected, obtained]) for obtained in (*Outcome, None)))
            for name, expected in zip(names, Outcome, strict=True)
        ],
    )


def _write_criteria(measurements: Sequence[Measurement]) -> str:
    """Shows the right values of each criterion, how the others are wrong and what was expected."""
    comparisons = measurements[0].comparisons
    expected = Counter(
        (criterion, comparison.expected.values[criterion])
        for comparison in comparisons
        for criterion in Criterion
    )
    rows = [
        (
            name_criterion(criterion),
            *(_describe_values(criterion, measurement) for measurement in measurements),
            *(str(expected[criterion, value]) for value in Value),
        )
        for criterion in Criterion
    ]
    rows.append(
        (
            "**Total de errores**",
            *(_describe_mistakes(Criterion, each) or "Ninguno" for each in measurements),
            *[""] * len(Value),
        )
    )
    value_names = [f"Se esperaba «{VALUE_NAMES[value]}»" for value in Value]
    return "\n\n".join(
        (
            "## Aciertos por criterio",
            "Si casi todas las notas tienen el mismo valor, acertar es fácil: por eso se muestra "
            "cuántas tienen cada uno. En una exclusión, «cumple» quiere decir que el paciente "
            "queda excluido.",
            "Inventado: se esperaba «sin información» y dio otro valor. Omitido: al revés. "
            "Mal leído: la nota trae el dato y dio otro.",
            write_table(("Criterio", *_name_columns(measurements, "Aciertos"), *value_names), rows),
        )
    )


def _describe_values(criterion: Criterion, measurement: Measurement) -> str:
    """Returns how many values of a criterion are right, and how the others are wrong."""
    comparisons = measurement.comparisons
    mistakes = _describe_mistakes((criterion,), measurement)
    return f"{count_correct_values(comparisons)[criterion]} de {len(comparisons)}" + (
        f": {mistakes}" if mistakes else ""
    )


def _describe_mistakes(criteria: Iterable[Criterion], measurement: Measurement) -> str:
    """Returns how many values are wrong in each way, adding these criteria."""
    errors = count_value_errors(measurement.comparisons)
    totals = Counter()
    for criterion in criteria:
        totals.update({kind: errors[criterion, kind] for kind in ValueMistake})
    return ", ".join(
        _count(totals[kind], *MISTAKE_NAMES[kind]) for kind in ValueMistake if totals[kind]
    )


# Errors


def _write_errors(measurement: Measurement, is_alone: bool) -> str:
    """Shows every note with something wrong, from the most to the least serious."""
    owner = "" if is_alone else f" de la corrida {measurement.run_id}"
    errors = sort_errors(measurement.comparisons)
    if not errors:
        return f"## Errores{owner}\n\nNo hay errores."
    hidden_quotes = _find_hidden_quotes(measurement.checks)
    return "\n\n".join(
        (
            f"## Errores{owner}, del más grave al menos grave",
            *(
                f"### {number}. {_write_error(comparison, hidden_quotes)}"
                for number, comparison in enumerate(errors, start=1)
            ),
        )
    )


def _find_hidden_quotes(checks: Iterable[Check]) -> dict[Finding, str]:
    """Returns why the quotes of some criteria must not be copied in the report."""
    failures = {check.condition: check.failures + check.doubts for check in checks}
    altered = dict.fromkeys(failures[Condition.LITERAL_QUOTES], "no está en la nota")
    return altered | dict.fromkeys(failures[Condition.NO_PERSONAL_DATA], "posible dato personal")


def _write_error(comparison: NoteComparison, hidden_quotes: dict[Finding, str]) -> str:
    """Returns the title of an error and the criteria that were wrong."""
    expected = f"«{OUTCOME_NAMES[comparison.expected.outcome]}»"
    if comparison.obtained is None:
        reason = comparison.unprocessed_reason
        detail = (
            f"Motivo: {UNPROCESSED_REASON_NAMES[reason]}." if reason else "No está en la corrida."
        )
        return f"{comparison.note_id}: se esperaba {expected} y no se procesó\n\n{detail}"

    rows = [
        _describe_wrong_value(comparison, evaluation, hidden_quotes)
        for evaluation in comparison.obtained.criteria
        if evaluation.value is not comparison.expected.values[evaluation.criterion]
    ]
    if comparison.obtained.outcome is comparison.expected.outcome:
        title = f"el resultado es correcto, {expected}, pero no todos los criterios"
    else:
        obtained = OUTCOME_NAMES[comparison.obtained.outcome]
        title = f"se esperaba {expected} y quedó «{obtained}»"
    columns = ("Criterio", "Se esperaba", "Quedó", "Cita o motivo, según el sistema")
    detail = write_table(columns, rows) if rows else "Los 7 criterios son los esperados."
    return f"{comparison.note_id}: {title}\n\n{detail}"


def _describe_wrong_value(
    comparison: NoteComparison,
    evaluation: CriterionEvaluation,
    hidden_quotes: dict[Finding, str],
) -> tuple[str, ...]:
    """Returns a wrong criterion, with what was expected and what supports the answer."""
    hidden_reason = hidden_quotes.get(Finding(comparison.note_id, evaluation.criterion))
    return (
        name_criterion(evaluation.criterion),
        VALUE_NAMES[comparison.expected.values[evaluation.criterion]],
        VALUE_NAMES[evaluation.value],
        _describe_support(evaluation, hidden_reason),
    )


def _describe_support(evaluation: CriterionEvaluation, hidden_reason: str | None) -> str:
    """Returns the reason of an answer and its quotes, unless they must stay hidden."""
    reason = explain_no_answer(evaluation)
    parts = [reason] if reason else []
    if hidden_reason:
        parts.append(f"cita no mostrada: {hidden_reason}")
    elif evaluation.quotes:
        parts.append(" ".join(_write_quote(quote) for quote in evaluation.quotes))
    return ": ".join(parts)


def _write_quote(quote: Quote) -> str:
    """Returns the sentence of a quote, or its fragment, so that Markdown shows it as it is."""
    text = re.sub(r"[\r\n]+", " ", quote.full_sentence or quote.fragment)
    return f"«{MARKDOWN_SIGN.sub(r'\\\g<0>', text)}»"


# Pieces of text


def write_table(columns: Sequence[str], rows: Iterable[Sequence[str]]) -> str:
    """Returns a Markdown table."""
    lines = [columns, ["---"] * len(columns), *rows]
    return "\n".join(f"| {' | '.join(cells)} |" for cells in lines)


def _mark(text: str, is_within_limit: bool) -> str:
    """Says in words, and in bold, that a figure is beyond its limit."""
    return text if is_within_limit else f"**{text}, fuera del límite**"


def _count(count: int, singular: str, plural: str) -> str:
    """Returns a number with its word."""
    return f"{count} {singular if count == 1 else plural}"
