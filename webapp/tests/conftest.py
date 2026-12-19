"""Gives each test its own folder, and keeps it away from the real models."""

import os

import pytest
import sample_project
import streamlit as st

from trial_screening.assistant import claude, ollama
from trial_screening.assistant.model import ModelError


def fail():
    """A model that is not ready."""
    raise ModelError


@pytest.fixture(autouse=True)
def project(tmp_path, monkeypatch):
    """A folder like the project's, with the file of the notes and without any result."""
    sample_project.write_notes(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ollama, "describe_model", fail)
    monkeypatch.setattr(claude, "describe_model", fail)
    # The commands run in another process, where those changes do not arrive.
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    (blocked / "claude.cmd").write_text("@exit /b 1\n", encoding="utf-8")
    (blocked / "claude").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    (blocked / "claude").chmod(0o755)
    monkeypatch.setenv("PATH", str(blocked), prepend=os.pathsep)
    st.cache_data.clear()
    st.cache_resource.clear()
    return tmp_path
