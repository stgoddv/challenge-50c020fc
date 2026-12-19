"""Checks that the git hook rejects pushes to main and lets other branches through."""

import os
import subprocess
from pathlib import Path

import pytest

HOOKS_FOLDER = Path(__file__).parents[1] / ".githooks"
REJECTION = "Direct pushes to main are not allowed"


def run_git(folder: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    """Runs git in a folder without raising when it fails."""
    # During a rebase git sets GIT_DIR, which would make these commands change the real repository.
    environment = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    return subprocess.run(
        ["git", *arguments], cwd=folder, env=environment, capture_output=True, text=True
    )


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    """Creates a repository with one commit, a feature branch, the hook and a local remote."""
    remote = tmp_path / "remote.git"
    local = tmp_path / "local"
    local.mkdir()
    for folder, arguments in [
        (tmp_path, ["init", "--bare", str(remote)]),
        (local, ["init", "--initial-branch=main"]),
        (local, ["config", "user.name", "Test"]),
        (local, ["config", "user.email", "test@example.com"]),
        (local, ["config", "commit.gpgsign", "false"]),
        (local, ["commit", "--allow-empty", "--message=Start"]),
        (local, ["remote", "add", "origin", str(remote)]),
        (local, ["switch", "--create", "feature"]),
        (local, ["push", "origin", "main", "feature"]),
        (local, ["commit", "--allow-empty", "--message=Change"]),
        (local, ["config", "core.hooksPath", str(HOOKS_FOLDER)]),
    ]:
        run_git(folder, *arguments).check_returncode()
    return local


@pytest.mark.parametrize(
    "arguments",
    [["HEAD:main"], ["feature", "HEAD:main"], ["--delete", "main"], ["--all"]],
)
def test_push_that_changes_main_is_rejected(repository: Path, arguments: list[str]):
    run_git(repository, "branch", "--force", "main", "feature").check_returncode()

    result = run_git(repository, "push", "origin", *arguments)

    assert result.returncode != 0
    assert REJECTION in result.stderr


def test_push_to_a_feature_branch_is_accepted(repository: Path):
    result = run_git(repository, "push", "origin", "feature")

    assert result.returncode == 0, result.stderr
