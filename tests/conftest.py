"""Keeps every test away from the real Claude, which uses the subscription of whoever runs it."""

import os
import shutil
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def blocked_claude(tmp_path_factory):
    """A folder with a program named claude that always fails."""
    folder = tmp_path_factory.mktemp("blocked")
    (folder / "claude.cmd").write_text("@exit /b 1\n", encoding="utf-8")
    (folder / "claude").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    (folder / "claude").chmod(0o755)
    return folder


@pytest.fixture(autouse=True)
def keep_away_from_claude(request, monkeypatch, blocked_claude):
    """Puts that program first. A fault in the code could otherwise send notes and spend quota."""
    if request.node.get_closest_marker("claude"):
        return
    monkeypatch.setenv("PATH", str(blocked_claude), prepend=os.pathsep)
    assert Path(shutil.which("claude")).parent == blocked_claude
