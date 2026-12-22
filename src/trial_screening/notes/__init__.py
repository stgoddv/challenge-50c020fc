"""Reads clinical notes without changing their text.

In reading order:

- reading: opens a file of notes, and sets its invalid rows apart.
- quotes: copies a quote from a note, and rejects one that is not literally in it.
- values: reads the numbers and dates of a text.

How it works: docs/implementation/evaluation-flow.md and docs/implementation/verification.md
"""
