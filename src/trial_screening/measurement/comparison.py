"""Writes several runs of the same notes side by side: what each gets right, and what it costs."""

from collections.abc import Collection, Sequence

from trial_screening.domain import Criterion, Evaluator, Outcome, Run, Verification
from trial_screening.measurement.measuring import (
    Measurement,
    count_correct_values,
    count_outcomes,
)
from trial_screening.measurement.report import (
    NO_MODEL,
    TITLES,
    WARNINGS,
    AnswerGroup,
    count_expected,
    count_obtained,
    describe_evaluator,
    describe_time,
    warn_of_other_version,
    write_table,
)

PERCENTS = (50, 100)
ROWS = (
    "Candidatos descartados por error",
    "Otros descartes equivocados",
    "**Resultados correctos**",
    "Candidatos falsos",
    "Enviadas a «revisar»",
    "No procesadas",
    "Criterios correctos, de 7 por nota",
    "Preguntas al modelo por nota",
    "Segundos por nota (mediana / máximo)",
    "¿El texto sale del equipo?",
)
# What is gained and what is paid. Which one is better depends on what an error costs.
TRADE_OFFS = {
    Verification.NONE: (
        "**Sin confirmar.** Se usa lo que dijo el modelo si su cita está en la nota. Responde más "
        "criterios. A cambio, un error suyo llega al resultado, y puede descartar a un candidato: "
        "por eso no crea avisos."
    ),
    Verification.CODE: (
        "**Confirma el código.** Un dato se usa solo si el código lee lo mismo. Para que pase un "
        "error, tienen que equivocarse los dos. A cambio, una frase clara que el código no conoce "
        "queda en «revisar»."
    ),
    Verification.SECOND_ROUND: (
        "**Segunda ronda.** Si el código no reconoce la frase, se le vuelve a preguntar al modelo, "
        "y basta que repita el dato. Responde más criterios, y para descartar sigue haciendo falta "
        "el código. A cambio, hace más preguntas, y un error repetido puede dar un candidato falso."
    ),
}
KEYWORD_RULE = (
    "**Regla simple.** No usa un modelo, y responde al instante. A cambio, decide sola: ante una "
    "frase que no conoce se equivoca en vez de dudar."
)


def write_comparison(
    group: AnswerGroup,
    measurements: Sequence[Measurement],
    sent_out: Collection[int],
    measuring_version: str,
) -> str:
    """Returns the table of the runs. The notes of those in "sent_out" left this computer."""
    figures = [_list_figures(each, each.run_id in sent_out) for each in measurements]
    columns = [f"Corrida {each.run_id}: {describe_evaluator(each.run)}" for each in measurements]
    note_count = len(measurements[0].comparisons)
    parts = (
        f"# Comparación: {note_count} {TITLES[group]}",
        f"> {WARNINGS[group]}",
        *warn_of_other_version(measurements[0].run, measuring_version),
        write_table(("", *columns), zip(ROWS, *figures, strict=True)),
        "Las preguntas y los segundos son de todas las notas enviadas al modelo.",
        "## Qué se gana y qué se paga",
        *dict.fromkeys(_explain(each.run) for each in measurements),
    )
    return "\n\n".join(parts) + "\n"


def _list_figures(measurement: Measurement, is_sent_out: bool) -> tuple[str, ...]:
    """Returns the column of a run, in the order of the rows."""
    counts = count_outcomes(measurement.comparisons)
    candidates, reviews = (
        count_expected(each, counts) for each in (Outcome.CANDIDATE, Outcome.REVIEW)
    )
    right_candidates = counts[Outcome.CANDIDATE, Outcome.CANDIDATE]
    right_values = count_correct_values(measurement.comparisons).total()
    return (
        f"{counts[Outcome.CANDIDATE, Outcome.NOT_CANDIDATE]} de {candidates}",
        str(counts[Outcome.REVIEW, Outcome.NOT_CANDIDATE]),
        f"**{sum(counts[each, each] for each in Outcome)} de {counts.total()}**",
        str(count_obtained(Outcome.CANDIDATE, counts) - right_candidates),
        f"{count_obtained(Outcome.REVIEW, counts)}; lo correcto: {reviews}",
        str(count_obtained(None, counts)),
        f"{right_values} de {len(Criterion) * counts.total()}",
        _describe_questions(measurement),
        describe_time(measurement, PERCENTS),
        "Sí" if is_sent_out else "No",
    )


def _describe_questions(measurement: Measurement) -> str:
    """Returns how many questions a note took on average, without counting the retries."""
    if not measurement.exchanges:
        return NO_MODEL
    average = measurement.question_count / len(measurement.exchanges)
    return f"{average:.2f}".replace(".", ",")


def _explain(run: Run) -> str:
    """Returns what is gained and paid with the way a run got its facts."""
    return KEYWORD_RULE if run.evaluator is Evaluator.KEYWORD_RULE else TRADE_OFFS[run.verification]
