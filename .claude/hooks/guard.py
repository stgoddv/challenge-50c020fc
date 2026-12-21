"""Blocks shell commands that would show the labeled notes or bypass the pull request flow.

It reads the text of the command, so it stops accidents, not someone determined to get around it.
"""

import json
import re
import sys

PROTECTED_FILE = re.compile(r"etiquetas(?:\.[\w*?\[]|[*?\[])|notas_clinicas", re.IGNORECASE)
# The official package, in this repository or in any folder where it was unpacked.
PROTECTED_FOLDER_WILDCARD = re.compile(
    r"(data[/\\]+official|estudios_clinicos)[/\\]+[^\s\"']*[*?\[]", re.IGNORECASE
)
RECURSIVE_SEARCH = re.compile(
    r"\bgrep\s+(?:\S+\s+)*?(?:-[a-zA-Z]*[rR][a-zA-Z]*|--recursive)\b|(?:^|[\s;|&(])rg\s|\bfindstr\b[^|;]*/s\b",
    re.IGNORECASE,
)
# Folders that may hold the protected files, or a search with no folder at all.
BROAD_TARGET = re.compile(
    r"(?:^|[\s=])(?:\.[/\\]?|data|tmp|(?:\S*[/\\])?(?:data|tmp))[/\\]?(?=$|[\s\"';|&)])"
)
SAFE_TARGET = re.compile(
    r"(?:^|[\s\"'/\\])(?:docs|src|tests|config|reports|\.github|\.githooks|\.claude|[\w.-]+\.\w+)\b"
)

PULL_REQUEST_DECISION = re.compile(r"\bgh(?:\.exe)?\s+(?:-\S+\s+\S+\s+)*pr\s+(?:merge|review)\b")
GITHUB_API_WRITE = re.compile(
    r"\bgh(?:\.exe)?\s+api\b(?=[^|;&\n]*(?:\s-X\s*[\"']?(?!GET)[A-Z]|\s--method[\s=][\"']?(?!GET)[A-Z]"
    r"|\s-[fF][\s=]|\s--(?:raw-)?field[\s=]|\s--input[\s=]))"
)
PUSH_WITHOUT_HOOK = re.compile(
    r"\bpush\b[^|;&\n]*--no-verify|\bcore\.hooksPath\b|\bgit\b[^|;&\n]*\bsend-pack\b", re.IGNORECASE
)


def find_problem(command: str) -> str | None:
    """Returns why the command is not allowed, or None when it is."""
    if PROTECTED_FILE.search(command) or PROTECTED_FOLDER_WILDCARD.search(command):
        return (
            "it names the labeled notes or their answers. Work with the unlabeled ones, or count "
            "without showing rows."
        )
    if any(is_broad_search(part) for part in re.split(r"[;\n]|&&|\|\||\|", command)):
        return "a recursive search here would also read the labeled notes. Name docs, src or tests."
    if PULL_REQUEST_DECISION.search(command):
        return "only a person approves or merges a pull request."
    if GITHUB_API_WRITE.search(command):
        return "writing through the GitHub API can change main without a pull request."
    if PUSH_WITHOUT_HOOK.search(command):
        return "it would skip the hook that protects main."
    return None


def is_broad_search(part: str) -> bool:
    """Tells whether a recursive search reaches the folders with the protected files."""
    if not RECURSIVE_SEARCH.search(part):
        return False
    return bool(BROAD_TARGET.search(part)) or not SAFE_TARGET.search(part)


def main() -> None:
    """Reads the tool call and exits with 2 to block it."""
    call = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    problem = find_problem(call.get("tool_input", {}).get("command", ""))
    if problem:
        print(f"Blocked: {problem}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
