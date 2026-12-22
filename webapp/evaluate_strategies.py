"""Evaluates the notes with the three strategies, and asks the model only once.

The app runs it in another process. It is a single one, so that cancelling stops everything.
"""

import sys
from collections.abc import Sequence

from commands import NOTE_SELECTION, find_recording, read_log
from strategies import EVALUATION_ORDER, Strategy
from trial_screening import cli
from trial_screening.domain import Evaluator


def main(source: Sequence[str]) -> int:
    """Evaluates with each strategy, even if another one fails. Returns the exit code."""
    first, *others, keyword_rule = EVALUATION_ORDER
    exit_codes = [_evaluate(first, source)]
    if cli.ModelSource.RECORDING not in source:
        recording = find_recording(read_log())
        if recording is None:
            return exit_codes[0]
        source = ("--model", cli.ModelSource.RECORDING, "--recording", recording)
    exit_codes += [_evaluate(strategy, source) for strategy in others]
    # The keyword rule is saved only after a run of the assistant: alone, it would look like a
    # whole evaluation.
    if any(code == 0 for code in exit_codes):
        exit_codes.append(_evaluate(keyword_rule, source))
    return max(exit_codes)


def _evaluate(strategy: Strategy, source: Sequence[str]) -> int:
    """Runs the command with a strategy. The keyword rule does not use the answers of a model."""
    if strategy is Evaluator.KEYWORD_RULE:
        options = ("--evaluator", strategy)
    else:
        options = (*source, "--verify", strategy)
    return cli.main(["evaluate", "--notes", NOTE_SELECTION, *options])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
