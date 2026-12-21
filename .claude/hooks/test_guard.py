"""Checks what the guard blocks and what it lets through."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from guard import find_problem  # noqa: E402

BLOCKED = [
    "cat data/official/etiquetas.csv",
    "python -c \"open('data/official/notas_clinicas.csv')\"",
    "git show HEAD:data/official/etiquetas.csv",
    "Get-Content data\\official\\etiquetas.csv",
    "Get-Content copy-of-etiquetas.*",
    "head -3 data/official/*.csv",
    "head -3 unpacked/estudios_clinicos/*.csv",
    "grep -rn insulina .",
    "grep -rn insulina",
    "grep -rn insulina data",
    "grep --recursive insulina tmp",
    "cd docs && grep -R insulina ../data",
    "rg insulina",
    "gh pr merge 2 --merge",
    "gh pr review 2 --approve",
    "gh -R owner/repo pr merge 2",
    "gh api -X PUT repos/o/r/pulls/2/merge",
    "gh api repos/o/r/merges -f base=main",
    "gh api --method=PATCH repos/o/r/git/refs/heads/main",
    "git push --no-verify origin HEAD:main",
    "git -C . push origin HEAD:main --no-verify",
    "git -c core.hooksPath=/dev/null push origin HEAD:main",
    "git send-pack origin HEAD:main",
]
ALLOWED = [
    "PYTHONIOENCODING=utf-8 uv run --no-sync python count_notes.py data/official",
    "grep -rn D110 docs",
    'grep -rn "data" docs src',
    "grep -n D110 docs/roadmap.md",
    "rg insulina docs",
    "ls data/official",
    "git push -u origin docs/domain-model",
    "git push --force-with-lease origin fix/main-menu",
    "gh pr create --title x --body-file y",
    "gh pr checks 2",
    "gh api repos/o/r/releases/latest --jq .tag_name",
    "gh api -X GET repos/o/r",
    "git commit -m 'docs: explain the merge'",
    "uv run pytest",
]


@pytest.mark.parametrize("command", BLOCKED)
def test_blocks(command):
    """The guard gives a reason to stop the command."""
    assert find_problem(command)


@pytest.mark.parametrize("command", ALLOWED)
def test_allows(command):
    """The guard lets the command through."""
    assert find_problem(command) is None
