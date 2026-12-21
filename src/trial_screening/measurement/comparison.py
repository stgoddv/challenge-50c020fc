"""Writes several runs of the same notes side by side: what each gets right, and what it costs."""

from collections import Counter
from collections.abc import Collection, Sequence

from trial_screening.domain import Criterion, Evaluator, Outcome, Run, Verification
from trial_screening.measurement.measuring import (
    MAXIMUM_DISCARDED_CANDIDATES,
    MAXIMUM_DISCARDED_REVIEWS,
    Measurement,
    count_correct_values,
    count_outcomes,
)
from trial_screening.measurement.report import (
    NO_CASES,
    TITLES,
    WARNINGS,
    AnswerGroup,
    count_expected,
    count_obtained,
    describe_discarded,
    describe_evaluator,
    describe_time,
    omit_margin,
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
    "Revisión innecesaria",
    "No procesadas",
    "Criterios correctos, de 7 por nota",
    "Segundos por nota (mediana / máximo)",
    "¿El texto sale del equipo?",
    "Recall",
    "Precision",
    "NPV",
    "Accuracy",
    "Abstention rate",
)
# What is gained and what is paid. Which one is better depends on what an error costs.
TRADE_OFFS = {
    Verification.NONE: (
        "**Sin verificación extra.** Se usa lo que dijo el modelo si su cita está en la nota. "
        "Puede responder más criterios. A cambio, un error suyo llega al resultado, y puede "
        "descartar a un candidato."
    ),
    Verification.CODE: (
        "**Con verificación extra.** Un dato se usa solo si el código lee lo mismo. Para que pase "
        "un error, tienen que equivocarse los dos. A cambio, una frase clara que el código no "
        "conoce puede quedar en «revisar»."
    ),
}
KEYWORD_RULE = (
    "**Regla simple.** No usa un modelo, y responde al instante. A cambio, decide sola: ante una "
    "frase que no conoce puede equivocarse en vez de dudar."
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
        "Los segundos son de todas las notas enviadas al modelo, y suman los reintentos.",
        "## Qué se gana y qué se paga",
        *dict.fromkeys(_explain(each.run) for each in measurements),
    )
    return "\n\n".join(parts) + "\n"


def _list_figures(measurement: Measurement, is_sent_out: bool) -> tuple[str, ...]:
    """Returns the column of a run, in the order of the rows."""
    counts = count_outcomes(measurement.comparisons)
    reviews = count_expected(Outcome.REVIEW, counts)
    right_candidates = counts[Outcome.CANDIDATE, Outcome.CANDIDATE]
    right_values = count_correct_values(measurement.comparisons).total()
    return (
        describe_discarded(Outcome.CANDIDATE, MAXIMUM_DISCARDED_CANDIDATES, omit_margin, counts),
        describe_discarded(Outcome.REVIEW, MAXIMUM_DISCARDED_REVIEWS, omit_margin, counts),
        f"**{sum(counts[each, each] for each in Outcome)} de {counts.total()}**",
        str(count_obtained(Outcome.CANDIDATE, counts) - right_candidates),
        f"{count_obtained(Outcome.REVIEW, counts)}; lo correcto: {reviews}",
        str(_count_unneeded_reviews(counts)),
        str(count_obtained(None, counts)),
        f"{right_values} de {len(Criterion) * counts.total()}",
        describe_time(measurement, PERCENTS),
        "Sí" if is_sent_out else "No",
        *_list_technical_figures(counts),
    )


def _count_unneeded_reviews(counts: Counter) -> int:
    """Counts the notes sent to «revisar» whose right answer was another one."""
    return sum(
        count
        for (expected, obtained), count in counts.items()
        if obtained is Outcome.REVIEW and expected is not Outcome.REVIEW
    )


def _list_technical_figures(counts: Counter) -> tuple[str, ...]:
    """Returns recall, precision, NPV, accuracy and abstention rate. A candidate is positive."""
    right = {outcome: counts[outcome, outcome] for outcome in Outcome}
    return (
        _describe_rate(right[Outcome.CANDIDATE], count_expected(Outcome.CANDIDATE, counts)),
        _describe_rate(right[Outcome.CANDIDATE], count_obtained(Outcome.CANDIDATE, counts)),
        _describe_rate(right[Outcome.NOT_CANDIDATE], count_obtained(Outcome.NOT_CANDIDATE, counts)),
        _describe_rate(sum(right.values()), counts.total()),
        _describe_rate(count_obtained(Outcome.REVIEW, counts), counts.total()),
    )


def _describe_rate(successes: int, total: int) -> str:
    """Returns a percentage, rounded half up, with the count that it comes from."""
    if not total:
        return NO_CASES
    percent = (200 * successes + total) // (2 * total)
    return f"{percent} % ({successes} de {total})"


def _explain(run: Run) -> str:
    """Returns what is gained and paid with the way a run got its facts."""
    return KEYWORD_RULE if run.evaluator is Evaluator.KEYWORD_RULE else TRADE_OFFS[run.verification]
