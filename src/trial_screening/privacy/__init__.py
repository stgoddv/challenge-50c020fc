"""Hides personal data, and authorizes or blocks each text before it is sent.

In reading order:

- redaction: hides what it recognizes, with the words of vocabulary and common_names.txt.
- review: blocks a text that may still have something, with rules of its own.
- text: the little that both share.

Rules: docs/specs/evaluate-notes.md, steps 2 and 3
"""
