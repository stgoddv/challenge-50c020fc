"""Writes a measurement as a Markdown report. It shows figures and errors, never a conclusion."""

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from enum import StrEnum
from pathlib import Path

from trial_screening.domain import Criterion, CriterionEvaluation, Outcome, Quote, Value
from trial_screening.measurement.checks import Finding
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
    count_correct_values,
    count_outcomes,
    find_only_correct,
    sort_errors,
)
from trial_screening.study.wording import (
    CRITERION_NAMES,
    EVALUATOR_NAMES,
    EXCLUSIONS,
    MISSING_PART_NAMES,
    NOT_APPLICABLE_REASON_NAMES,
    OUTCOME_NAMES,
    UNKNOWN_REASON_NAMES,
    UNPROCESSED_REASON_NAMES,
    VALUE_NAMES,
)

VERSION_LENGTH = 12
NO_CASES = "Sin casos"

CONDITION_NAMES = {
    Condition.CANDIDATES_KEPT: "CA1. Ningún candidato queda como «no candidato»",
    Condition.LITERAL_QUOTES: "CA2. Toda cita está tal cual en su nota",
    Condition.NO_PERSONAL_DATA: "CA3. Ningún dato personal a la vista",
    Condition.MISSING_HBA1C: (
        "CA4. Sin HbA1c, queda sin información y, si nada más lo descarta, en «revisar»"
    ),
    Condition.INSULIN_USE: "CA5. Con uso de insulina, queda «no candidato»",
}


class AnswerGroup(StrEnum):
    """Where the expected answers come from. It changes the title, the warning and the minimums."""

    UNLABELED = "unlabeled"
    OWN = "own"


TITLES = {
    AnswerGroup.UNLABELED: "notas sin etiqueta oficial",
    AnswerGroup.OWN: "casos propios",
}
WARNINGS = {
    AnswerGroup.UNLABELED: (
        "Las respuestas esperadas son nuestras, y con estas notas se construyó el sistema. "
        "Sirve para encontrar errores, no para decir cuánto acierta."
    ),
    AnswerGroup.OWN: (
        "Son notas difíciles que escribimos nosotros, con su respuesta. "
        "Sirven para encontrar errores, no para decir cuánto acierta el sistema."
    ),
}


def write_report(group: AnswerGroup, main: Measurement, other: Measurement | None = None) -> str:
    """Returns the report of a run, next to another one if it is given."""
    measurements = (main,) if other is None else (main, other)
    sections = (
        _write_introduction(group, measurements),
        _write_results(group, measurements),
        _write_conditions(measurements),
        _write_outcomes(measurements),
        _write_criteria(measurements),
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


def _write_introduction(group: AnswerGroup, measurements: Sequence[Measurement]) -> str:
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
            _write_table(
                ("Corrida", "Quién respondió", "Fecha", "Versión", "Notas"),
                [_describe_run(measurement) for measurement in measurements],
            ),
        )
    )


def _describe_run(measurement: Measurement) -> tuple[str, ...]:
    """Returns what identifies a run. The date is its own, so measuring again changes nothing."""
    run = measurement.run
    note_count = len(run.evaluations) + len(run.unprocessed)
    answered = sum(
        comparison.obtained is not None or comparison.unprocessed_reason is not None
        for comparison in measurement.comparisons
    )
    with_answer = "" if answered == note_count else f", {answered} con respuesta esperada"
    return (
        str(measurement.run_id),
        EVALUATOR_NAMES[run.evaluator].capitalize(),
        f"{run.started_at:%Y-%m-%d %H:%M} UTC",
        run.version[:VERSION_LENGTH],
        f"{note_count}{with_answer}, de `{run.source_file}`",
    )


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
    has_minimums = group is AnswerGroup.UNLABELED
    counts = [count_outcomes(measurement.comparisons) for measurement in measurements]
    rows = [
        (
            "Candidatos descartados por error",
            f"{MAXIMUM_DISCARDED_CANDIDATES} (requisito)",
            *(
                _describe_discarded(each, Outcome.CANDIDATE, MAXIMUM_DISCARDED_CANDIDATES)
                for each in counts
            ),
        ),
        (
            "**Resultados correctos**",
            _describe_minimum(MINIMUM_CORRECT, has_minimums),
            *(_describe_correct(each, has_minimums) for each in counts),
        ),
        (
            "«Revisar» descartados por error",
            f"{MAXIMUM_DISCARDED_REVIEWS} (meta propia)",
            *(
                _describe_discarded(each, Outcome.REVIEW, MAXIMUM_DISCARDED_REVIEWS)
                for each in counts
            ),
        ),
        (
            "Candidatos detectados",
            _describe_minimum(MINIMUM_DETECTED, has_minimums),
            *(_describe_detected(each, has_minimums) for each in counts),
        ),
        (
            "Marcados «posible candidato» que sí lo eran",
            "—",
            *(_describe_right_candidates(each) for each in counts),
        ),
        (
            "Enviadas a «revisar»",
            f"Lo correcto: {_count_expected(counts[0], Outcome.REVIEW)}",
            *(str(_count_obtained(each, Outcome.REVIEW)) for each in counts),
        ),
    ]
    columns = ("", "Debe ser", *_name_columns(measurements, "Quedó"))
    parts = ["## Resultado", _write_table(columns, rows)]
    if len(measurements) > 1:
        parts.append(_write_only_correct(*measurements))
    return "\n\n".join(parts)


def _describe_discarded(counts: Counter, expected: Outcome, maximum: int) -> str:
    """Returns how many notes that should not be discarded were, out of the processed ones."""
    discarded = counts[expected, Outcome.NOT_CANDIDATE]
    unprocessed = counts[expected, None]
    processed = _count_expected(counts, expected) - unprocessed
    text = f"{discarded} de {processed}" if processed else NO_CASES
    return _mark(text, discarded <= maximum) + _mention_unprocessed(unprocessed)


def _describe_minimum(minimum: int, has_minimums: bool) -> str:
    """Returns a minimum of ours, which only means something for a group of 30 notes."""
    return f"{minimum} o más (meta propia)" if has_minimums else "—"


def _describe_correct(counts: Counter, has_minimums: bool) -> str:
    """Returns how many notes have the expected outcome, always in bold."""
    correct = sum(counts[outcome, outcome] for outcome in Outcome)
    text = f"{correct} de {counts.total()}"
    if has_minimums and correct < MINIMUM_CORRECT:
        return _mark(text, False)
    return f"**{text}**"


def _describe_detected(counts: Counter, has_minimums: bool) -> str:
    """Returns how many candidates were recognized as such."""
    detected = counts[Outcome.CANDIDATE, Outcome.CANDIDATE]
    text = f"{detected} de {_count_expected(counts, Outcome.CANDIDATE)}"
    return _mark(text, not has_minimums or detected >= MINIMUM_DETECTED)


def _describe_right_candidates(counts: Counter) -> str:
    """Returns how many of the notes marked as a candidate are one."""
    marked = _count_obtained(counts, Outcome.CANDIDATE)
    return f"{counts[Outcome.CANDIDATE, Outcome.CANDIDATE]} de {marked}" if marked else NO_CASES


def _count_expected(counts: Counter, outcome: Outcome) -> int:
    """Adds a row of the table: the notes that should have an outcome."""
    return sum(count for (expected, _), count in counts.items() if expected is outcome)


def _count_obtained(counts: Counter, outcome: Outcome) -> int:
    """Adds a column of the table: the notes that were given an outcome."""
    return sum(count for (_, obtained), count in counts.items() if obtained is outcome)


def _write_only_correct(main: Measurement, other: Measurement) -> str:
    """Names the notes that only one of the two runs gets right."""
    pairs = ((main, other), (other, main))
    return " ".join(
        f"Solo acierta la corrida {one.run_id}: "
        f"{', '.join(find_only_correct(one, another)) or 'ninguna nota'}."
        for one, another in pairs
    )


# Conditions


def _write_conditions(measurements: Sequence[Measurement]) -> str:
    """Shows whether each condition holds, on how many cases, and where it fails."""
    unprocessed = [
        count_outcomes(measurement.comparisons)[Outcome.CANDIDATE, None]
        for measurement in measurements
    ]
    rows = [
        (
            CONDITION_NAMES[checks[0].condition],
            *map(_describe_check, checks, unprocessed),
        )
        for checks in zip(*(measurement.checks for measurement in measurements), strict=True)
    ]
    return "\n\n".join(
        (
            "## Condiciones obligatorias",
            "Vienen de los requisitos. Si una no se cumple, el sistema no se acepta.",
            _write_table(("Condición", *_name_columns(measurements, "Estado")), rows),
        )
    )


def _describe_check(check: Check, unprocessed_candidates: int) -> str:
    """Returns the state of a condition. Without cases it never says that it holds."""
    if check.condition is Condition.CANDIDATES_KEPT:
        return _describe_candidates_kept(check, unprocessed_candidates)
    if check.failures:
        return _describe_failures(check)
    if not check.cases:
        return NO_CASES
    if check.condition is Condition.NO_PERSONAL_DATA:
        # The rules do not see names, so this one never holds by itself.
        return (
            "Pendiente: no hay correos, teléfonos ni RUT en las citas de "
            f"{_count_notes(check.cases)}, y falta que una persona busque nombres"
        )
    if check.condition is Condition.LITERAL_QUOTES:
        return f"Se cumple, en {check.cases} {'cita' if check.cases == 1 else 'citas'}"
    return f"Se cumple, en {_count_notes(check.cases)}"


def _describe_candidates_kept(check: Check, unprocessed: int) -> str:
    """Returns the state of the first condition, with the candidates it could not be checked on."""
    if check.failures:
        text = _describe_failures(check)
    elif not check.cases:
        text = NO_CASES
    elif unprocessed:
        text = f"Se cumple, en {check.cases} de {check.cases + unprocessed}"
    else:
        text = f"Se cumple, en {_count_notes(check.cases)}"
    return text + _mention_unprocessed(unprocessed)


def _describe_failures(check: Check) -> str:
    """Returns the notes where a condition fails, without what it found there."""
    places = ", ".join(_describe_place(finding) for finding in check.failures)
    return f"**No se cumple: {places}**"


def _describe_place(finding: Finding) -> str:
    """Returns the note of a finding and, if it has one, its criterion."""
    if finding.criterion is None:
        return finding.note_id
    return f"{finding.note_id} ({CRITERION_NAMES[finding.criterion]})"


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
    return _write_table(
        ("Se esperaba", *names, "No procesada"),
        [
            (name, *(str(counts[expected, obtained]) for obtained in (*Outcome, None)))
            for name, expected in zip(names, Outcome, strict=True)
        ],
    )


def _write_criteria(measurements: Sequence[Measurement]) -> str:
    """Shows the right values of each criterion, and how many notes should have each value."""
    comparisons = measurements[0].comparisons
    correct = [count_correct_values(measurement.comparisons) for measurement in measurements]
    expected = Counter(
        (criterion, comparison.expected.values[criterion])
        for comparison in comparisons
        for criterion in Criterion
    )
    rows = [
        (
            _name_criterion(criterion),
            *(f"{each[criterion]} de {len(comparisons)}" for each in correct),
            *(str(expected[criterion, value]) for value in Value),
        )
        for criterion in Criterion
    ]
    value_names = [f"Se esperaba «{VALUE_NAMES[value]}»" for value in Value]
    return "\n\n".join(
        (
            "## Aciertos por criterio",
            "Si casi todas las notas tienen el mismo valor, acertar es fácil: por eso se muestra "
            "cuántas tienen cada uno. En una exclusión, «cumple» quiere decir que el paciente "
            "queda excluido.",
            _write_table(
                ("Criterio", *_name_columns(measurements, "Aciertos"), *value_names), rows
            ),
        )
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
    failures = {check.condition: check.failures for check in checks}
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
    columns = ("Criterio", "Se esperaba", "Quedó", "Cita o motivo")
    detail = _write_table(columns, rows) if rows else "Los 7 criterios son los esperados."
    return f"{comparison.note_id}: {title}\n\n{detail}"


def _describe_wrong_value(
    comparison: NoteComparison,
    evaluation: CriterionEvaluation,
    hidden_quotes: dict[Finding, str],
) -> tuple[str, ...]:
    """Returns a wrong criterion, with what was expected and what supports the answer."""
    hidden_reason = hidden_quotes.get(Finding(comparison.note_id, evaluation.criterion))
    return (
        _name_criterion(evaluation.criterion),
        VALUE_NAMES[comparison.expected.values[evaluation.criterion]],
        VALUE_NAMES[evaluation.value],
        _describe_support(evaluation, hidden_reason),
    )


def _describe_support(evaluation: CriterionEvaluation, hidden_reason: str | None) -> str:
    """Returns the reason of an answer and its quotes, unless they must stay hidden."""
    parts = []
    if evaluation.not_applicable_reason:
        parts.append(NOT_APPLICABLE_REASON_NAMES[evaluation.not_applicable_reason])
    if evaluation.unknown_reason:
        parts.append(UNKNOWN_REASON_NAMES[evaluation.unknown_reason])
    if evaluation.missing_part:
        parts[-1] += f", falta {MISSING_PART_NAMES[evaluation.missing_part]}"
    if hidden_reason:
        parts.append(f"cita no mostrada: {hidden_reason}")
    elif evaluation.quotes:
        parts.append(" ".join(_write_quote(quote) for quote in evaluation.quotes))
    return ": ".join(parts)


def _write_quote(quote: Quote) -> str:
    """Returns the sentence of a quote, or its fragment, without breaking the table."""
    text = re.sub(r"[\r\n]+", " ", quote.full_sentence or quote.fragment)
    return f"«{text.replace('|', r'\|')}»"


# Pieces of text


def _write_table(columns: Sequence[str], rows: Iterable[Sequence[str]]) -> str:
    """Returns a Markdown table."""
    lines = [columns, ["---"] * len(columns), *rows]
    return "\n".join(f"| {' | '.join(cells)} |" for cells in lines)


def _name_criterion(criterion: Criterion) -> str:
    """Returns the name of a criterion, and whether it excludes."""
    name = CRITERION_NAMES[criterion]
    return f"{name} (exclusión)" if criterion in EXCLUSIONS else name


def _mark(text: str, is_within_limit: bool) -> str:
    """Says in words, and in bold, that a figure is beyond its limit."""
    return text if is_within_limit else f"**{text}, fuera del límite**"


def _mention_unprocessed(count: int) -> str:
    """Returns how many notes were not processed, if there is any."""
    if not count:
        return ""
    return f"; {count} {'no procesada' if count == 1 else 'no procesadas'}"


def _count_notes(count: int) -> str:
    """Returns a number of notes."""
    return f"{count} {'nota' if count == 1 else 'notas'}"
