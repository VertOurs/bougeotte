# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

import os

# Before any import below: core/data.py binds gettext as an import side
# effect, so whatever locale is in the environment at that point sticks
# for the whole test session. Forced to "C" here so tests assert the
# English source strings regardless of the machine running them (this
# repo's own author runs a French locale).
os.environ["LANGUAGE"] = os.environ["LC_ALL"] = os.environ["LANG"] = "C"

import pytest

import bougeotte.core.data as data


@pytest.fixture
def isolated_app(tmp_path, monkeypatch):
    """Redirects every data/state path to a temporary directory. Never
    touches the user's real directory (~/.local/share/bougeotte).

    Returns the bougeotte.core.data module: its functions (load, save...)
    read their constants (DATA_DIR, DATA_FILE...) on this module, not on
    the re-exporting bougeotte package (see bougeotte/__init__.py):
    patching there would have no effect on the code actually run.
    """
    monkeypatch.setattr(data, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(data, "DATA_FILE", tmp_path / "data" / "data.json")
    monkeypatch.setattr(data, "OLD_DATA_DIR", tmp_path / "ancien-inexistant")
    monkeypatch.setattr(data, "STATE_DIR", tmp_path / "etat")
    monkeypatch.setattr(
        data, "SESSION_FILE", tmp_path / "etat" / "session_en_cours.json"
    )
    return data
