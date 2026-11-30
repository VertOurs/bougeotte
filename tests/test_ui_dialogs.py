# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Tests for the resumable/stale-session response handlers in
bougeotte.ui.dialogs: pure branching logic (no GTK widget touched), the
exact code the chantier 4c dialog rewrite was meant to fix (a session
marker cleared before an answer could arrive, see
docs/internal/ROADMAP.md). A bare stub stands in for Bougeotte: these two
handlers only ever call self.record_session()/self.resume_session(),
never anything GTK-specific.
"""

from datetime import datetime

from bougeotte.core.timer import FinishedSession
from bougeotte.ui.dialogs import DialogsMixin


class _StubBougeotte(DialogsMixin):
    def __init__(self):
        self.recorded = None
        self.resumed = None

    def record_session(self, phases, type_, when=None):
        self.recorded = (phases, type_, when)

    def resume_session(self, marker):
        self.resumed = marker


def _a_marker(accumulated=300):
    return {
        "mode": "program",
        "duration": 900,
        "clock_start": "2026-01-01T10:00:00",
        "accumulated": accumulated,
        "paused": False,
        "target_minutes": 15,
        "level": 12,
    }


def test_stale_session_response_add_clears_the_marker_and_records(isolated_app):
    isolated_app.write_session_marker(_a_marker())
    stub = _StubBougeotte()
    result = FinishedSession(
        minutes=5, phases=[{"minutes": 5, "level": 12}], session_type="short"
    )
    when = datetime(2026, 1, 1, 10, 0, 0)

    stub._on_stale_session_response(None, "add", result, when)

    assert isolated_app.read_session_marker() is None
    assert stub.recorded == (result.phases, result.session_type, when)


def test_stale_session_response_ignore_clears_the_marker_without_recording(
    isolated_app,
):
    isolated_app.write_session_marker(_a_marker())
    stub = _StubBougeotte()
    result = FinishedSession(
        minutes=5, phases=[{"minutes": 5, "level": 12}], session_type="short"
    )

    stub._on_stale_session_response(None, "ignore", result, datetime.now())

    assert isolated_app.read_session_marker() is None
    assert stub.recorded is None


def test_stale_session_response_dismissed_leaves_the_marker_untouched(isolated_app):
    """The whole point of the dialog rewrite: a dismissed dialog (no
    "add"/"ignore" response, e.g. the window was closed) must not lose the
    session. The same question has to come back at the next launch."""
    isolated_app.write_session_marker(_a_marker())
    stub = _StubBougeotte()
    result = FinishedSession(
        minutes=5, phases=[{"minutes": 5, "level": 12}], session_type="short"
    )

    stub._on_stale_session_response(None, "", result, datetime.now())

    assert isolated_app.read_session_marker() is not None
    assert stub.recorded is None


def test_resume_session_response_resume_calls_resume_session():
    stub = _StubBougeotte()
    fake_marker = {"mode": "program"}

    stub._on_resume_session_response(None, "resume", fake_marker)

    assert stub.resumed is fake_marker


def test_resume_session_response_discard_clears_the_marker(isolated_app):
    isolated_app.write_session_marker(_a_marker())
    stub = _StubBougeotte()

    stub._on_resume_session_response(
        None, "discard", isolated_app.read_session_marker()
    )

    assert isolated_app.read_session_marker() is None
    assert stub.resumed is None


def test_resume_session_response_dismissed_leaves_the_marker_untouched(isolated_app):
    isolated_app.write_session_marker(_a_marker())
    stub = _StubBougeotte()

    stub._on_resume_session_response(None, "", isolated_app.read_session_marker())

    assert isolated_app.read_session_marker() is not None
    assert stub.resumed is None
