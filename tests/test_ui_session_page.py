# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Tests for the periodic marker persistence in bougeotte.ui.session_page:
the chantier 4c fix for a session that ran uninterrupted and then crashed
losing all its progress (see core.timer.build_marker). Drives the real
tick() against a real core.timer.Timer with a fake clock, through a bare
stub for everything else (GTK widgets, never touched by the logic under
test here).
"""

from bougeotte.core.timer import start_timer
from bougeotte.ui.session_page import SessionPageMixin


class _Widget:
    """Swallows any attribute access or call, recursively (nested widgets,
    e.g. session_page.timer_label.set_label(...)); the logic under test
    here never reads anything back from the widgets it touches."""

    def __getattr__(self, _name):
        return self

    def __call__(self, *args, **kwargs):
        return None


class FakeClock:
    """A monotonic-like clock that only advances when told to."""

    def __init__(self, start: float = 0.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _StubSessionPage(SessionPageMixin):
    def __init__(self, timer):
        self.timer = timer
        self.data = {"weighings": []}
        self.tick_id = 0
        self.last_marker_minute = 0
        self.session_page = _Widget()


def test_tick_does_not_persist_before_a_full_minute_has_elapsed(isolated_app):
    clock = FakeClock()
    timer = start_timer(
        duration=1200, mode="program", target_minutes=20, level=12, clock=clock
    )
    stub = _StubSessionPage(timer)

    clock.advance(30)
    stub.tick()

    assert isolated_app.read_session_marker() is None


def test_tick_persists_the_marker_once_a_minute_has_elapsed(isolated_app):
    clock = FakeClock()
    timer = start_timer(
        duration=1200, mode="program", target_minutes=20, level=12, clock=clock
    )
    stub = _StubSessionPage(timer)

    clock.advance(65)
    stub.tick()

    marker = isolated_app.read_session_marker()
    assert marker is not None
    assert marker["accumulated"] == 65
    assert stub.last_marker_minute == 1


def test_tick_does_not_persist_again_within_the_same_elapsed_minute(isolated_app):
    clock = FakeClock()
    timer = start_timer(
        duration=1200, mode="program", target_minutes=20, level=12, clock=clock
    )
    stub = _StubSessionPage(timer)

    clock.advance(65)
    stub.tick()
    isolated_app.clear_session_marker()  # only the first write of this minute matters

    clock.advance(10)  # still minute 1
    stub.tick()

    assert isolated_app.read_session_marker() is None


def test_tick_persists_again_on_the_next_minute_boundary(isolated_app):
    clock = FakeClock()
    timer = start_timer(
        duration=1200, mode="program", target_minutes=20, level=12, clock=clock
    )
    stub = _StubSessionPage(timer)

    clock.advance(65)
    stub.tick()
    clock.advance(60)
    stub.tick()

    marker = isolated_app.read_session_marker()
    assert marker["accumulated"] == 125
    assert stub.last_marker_minute == 2
