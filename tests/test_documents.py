"""Checks that the documents point to what exists, and that no module is left out of them.

It cannot tell whether an explanation is still right: that is for whoever reviews the change.
"""

import re
from pathlib import Path

import pytest

PROJECT = Path(__file__).parent.parent
GUIDES = sorted((PROJECT / "docs/implementation").glob("*.md"))
DOCUMENTS = [
    PROJECT / "README.md",
    PROJECT / "CONTRIBUTING.md",
    PROJECT / "CLAUDE.md",
    PROJECT / "reports/README.md",
    PROJECT / "data/trap-cases/README.md",
    *sorted((PROJECT / "docs").glob("*.md")),
    *GUIDES,
]
SOURCES = (PROJECT / "src/trial_screening", PROJECT / "webapp")
LINK = re.compile(r"\]\((?!https?:)([^)\s]+)\)")
HEADING = re.compile(r"^#+ (.+)$", re.MULTILINE)
ANCHOR = re.compile(r'<a id="([^"]+)"')
FILE_NAME = re.compile(r"`(?:[\w./-]*/)?([\w-]+\.(?:py|toml|md|txt))`")
# What a guide names as code: a function, a constant or a class.
IDENTIFIER = re.compile(r"`(_?[A-Za-z]+(?:_\w+)+|[A-Z][a-z]+(?:[A-Z][a-z]+)+)`")
MAXIMUM_WORDS = 700


def name_document(path):
    return path.relative_to(PROJECT).as_posix()


def find_anchors(path):
    """Returns the places of a document that a link can point to, as GitHub names them."""
    text = path.read_text(encoding="utf-8")
    titles = [re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", title) for title in HEADING.findall(text)]
    names = {re.sub(r"[^\w\- ]", "", title.strip().lower()) for title in titles}
    return {name.replace(" ", "-") for name in names} | set(ANCHOR.findall(text))


def list_file_names():
    """Returns the name of every file that a guide may mention."""
    folders = ("src", "tests", "webapp", "docs", "reports", "data/trap-cases")
    paths = [path for folder in folders for path in (PROJECT / folder).rglob("*")]
    return {path.name for path in (*paths, *PROJECT.glob("*")) if path.is_file()}


@pytest.mark.parametrize("path", DOCUMENTS, ids=name_document)
def test_every_link_leads_somewhere(path):
    broken = []
    for target in LINK.findall(path.read_text(encoding="utf-8")):
        name, _, anchor = target.partition("#")
        linked = path.parent / name if name else path
        is_right = linked.exists() and (not anchor or anchor in find_anchors(linked))
        if not is_right:
            broken.append(target)
    assert broken == []


@pytest.mark.parametrize("path", [*GUIDES, PROJECT / "CONTRIBUTING.md"], ids=name_document)
def test_every_file_that_a_guide_names_exists(path):
    named = set(FILE_NAME.findall(path.read_text(encoding="utf-8")))
    assert named - list_file_names() == set()


@pytest.mark.parametrize("path", GUIDES, ids=name_document)
def test_everything_that_a_guide_names_is_in_the_code(path):
    files = [each for folder in (*SOURCES, PROJECT / "tests") for each in folder.rglob("*.py")]
    code = "\n".join(each.read_text(encoding="utf-8") for each in files)
    named = set(IDENTIFIER.findall(path.read_text(encoding="utf-8")))
    assert {name for name in named if not re.search(rf"\b{name}\b", code)} == set()


@pytest.mark.parametrize("path", GUIDES, ids=name_document)
def test_a_guide_stays_short(path):
    """One that grows too much mixes two subjects, or repeats what the code already says."""
    assert len(path.read_text(encoding="utf-8").split()) <= MAXIMUM_WORDS


def test_every_module_is_in_some_guide():
    named = {name for path in GUIDES for name in FILE_NAME.findall(path.read_text("utf-8"))}
    modules = {
        path.name
        for folder in SOURCES
        for path in folder.rglob("*.py")
        if not path.name.startswith("__") and "tests" not in path.parts
    }
    assert modules - named == set()
