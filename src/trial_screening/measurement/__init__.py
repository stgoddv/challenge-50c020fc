"""Compares saved runs with their expected answers. Only the command uses it.

In reading order:

- answers: reads the expected answers.
- measuring: compares a run with them, and decides whether each condition is met.
- checks and alert_checks: what measuring uses to find altered quotes, visible personal data and
  wrong alerts. They repeat some code on purpose, so that nothing is checked with itself.
- personal_data: reads the list that is made apart, for checks to search for it.
- estimates: the percentiles and the margins.
- report: writes everything above as Markdown.
- comparison: writes several runs side by side, with what each one costs.

How it works: docs/implementation/measurement.md. Limits and goals: docs/evaluation.md
"""
