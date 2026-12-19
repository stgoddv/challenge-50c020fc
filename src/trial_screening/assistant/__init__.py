"""Obtains the facts of a note with a language model, and accepts only what the note supports.

In reading order:

- extraction: the nine facts that are asked for, and the form of the answer.
- model, ollama and claude: what the models share, and how each one is asked.
- recording: asks with retries, and keeps the answers. An evaluation only reads them from there.
- facts: goes from a recorded answer to its verified facts.
- verification: accepts or rejects each fact, after mentions reads the same note on its own.

Rules and examples: docs/specs/verification.md
"""
