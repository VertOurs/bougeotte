# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Tests for the pure session timer (no GTK import needed, no real time
spent: the clock is a fake, controllable one)."""

from datetime import date, datetime, timedelta

from bougeotte.core.calculations import session_kcal
from bougeotte.core.timer import (
    build_marker,
    classify_session_type,
    classify_stale_marker,
    day_changed,
    is_marker_stale,
    marker_elapsed,
    marker_start,
    resume_timer,
    start_timer,
)


class FakeClock:
    """A monotonic-like clock that only advances when told to."""

    def __init__(self, start: float = 0.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


# -- classify_session_type -----------------------------------------------------


def test_classify_session_type_gentle_mode():
    assert classify_session_type("gentle", 1, 15) == "gentle"


def test_classify_session_type_free_mode():
    assert classify_session_type("free", 1, 15) == "free"


def test_classify_session_type_complete_when_minutes_reach_target():
    assert classify_session_type("program", 15, 15) == "complete"


def test_classify_session_type_short_when_minutes_fall_short():
    assert classify_session_type("program", 10, 15) == "short"


# -- Timer: elapsed / pause -----------------------------------------------------


def test_timer_elapsed_grows_with_the_clock():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    assert timer.elapsed() == 0
    clock.advance(30)
    assert timer.elapsed() == 30


def test_timer_toggle_pause_freezes_elapsed():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(30)
    timer.toggle_pause()
    assert timer.paused
    clock.advance(1000)  # time passes while paused: must not count
    assert timer.elapsed() == 30
    timer.toggle_pause()
    assert not timer.paused
    clock.advance(10)
    assert timer.elapsed() == 40


# -- Timer: level changes and phases --------------------------------------------


def test_timer_change_level_same_level_is_a_noop():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(30)
    timer.change_level(12)
    assert timer.phases == []
    assert timer.level == 12


def test_timer_change_level_closes_the_current_phase():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(30)
    timer.change_level(10)
    assert timer.phases == [(30, 12)]
    assert timer.level == 10
    assert timer.phase_started_at == 30


# -- Timer: tick -----------------------------------------------------------------


def test_timer_tick_half_time_fires_once():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(449)
    assert not timer.tick().half_time
    clock.advance(1)
    r = timer.tick()
    assert r.half_time
    clock.advance(1)
    assert not timer.tick().half_time  # already alerted, does not fire again


def test_timer_tick_last_minute_needs_a_long_enough_session():
    clock = FakeClock()
    short = start_timer(
        duration=100, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(100)  # remaining == 0, but duration <= 120
    assert not short.tick().last_minute


def test_timer_tick_last_minute_fires_in_the_final_minute():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(839)
    assert not timer.tick().last_minute
    clock.advance(1)
    assert timer.tick().last_minute


def test_timer_tick_finished_when_remaining_hits_zero():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(899)
    assert not timer.tick().finished
    clock.advance(1)
    assert timer.tick().finished


# -- Timer: finish -----------------------------------------------------------------


def test_timer_finish_discards_sessions_under_a_minute():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(20)
    result = timer.finish(automatic=False)
    assert result.minutes == 0
    assert result.phases == []


def test_timer_finish_automatic_uses_the_full_duration():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(1)  # the real tick loop would have reached 900 exactly
    result = timer.finish(automatic=True)
    assert result.minutes == 15
    assert result.session_type == "complete"
    assert sum(p["minutes"] for p in result.phases) == 15


def test_timer_finish_manual_uses_elapsed_time_and_classifies_as_short():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(600)  # 10 minutes, short of the 15-minute target
    result = timer.finish(automatic=False)
    assert result.minutes == 10
    assert result.session_type == "short"


def test_timer_finish_keeps_earlier_phases():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="free", target_minutes=15, level=12, clock=clock
    )
    clock.advance(300)
    timer.change_level(10)
    clock.advance(300)
    result = timer.finish(automatic=False)
    assert result.session_type == "free"
    assert [p["level"] for p in result.phases] == [12, 10]


# -- Timer: in_progress_kcal -----------------------------------------------------


def test_timer_in_progress_kcal_matches_a_finished_session():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(900)
    in_progress = timer.in_progress_kcal(80)
    finished = timer.finish(automatic=True)
    recorded = session_kcal(
        {"date": datetime.now().isoformat(), "phases": finished.phases},
        [{"date": "2020-01-01", "weight": 80}],
    )
    assert in_progress == recorded


# -- marker_elapsed / is_marker_stale --------------------------------------------


def test_marker_elapsed_running_counts_offline_time():
    maintenant = datetime(2026, 11, 26, 10, 0, 0)
    debut = (maintenant - timedelta(minutes=5)).isoformat()
    marker = {
        "paused": False,
        "accumulated": 0.0,
        "clock_start": debut,
        "duration": 900,
    }
    assert abs(marker_elapsed(marker, maintenant) - 300) < 1


def test_marker_elapsed_paused_ignores_offline_time():
    marker = {
        "paused": True,
        "accumulated": 300.0,
        "clock_start": "2026-01-01T00:00:00",
        "duration": 900,
    }
    assert marker_elapsed(marker, datetime(2030, 1, 1)) == 300.0


def test_is_marker_stale():
    maintenant = datetime(2026, 11, 26, 10, 0, 0)
    debut = (maintenant - timedelta(minutes=20)).isoformat()
    marker = {
        "paused": False,
        "accumulated": 0.0,
        "clock_start": debut,
        "duration": 900,
    }
    assert is_marker_stale(marker, maintenant)


# -- resume_timer -----------------------------------------------------------------


def test_resume_timer_running_counts_offline_time():
    maintenant = datetime(2026, 11, 26, 10, 0, 0)
    debut = (maintenant - timedelta(minutes=5)).isoformat()
    marker = {
        "paused": False,
        "accumulated": 0.0,
        "clock_start": debut,
        "duration": 900,
        "mode": "program",
        "target_minutes": 15,
        "level": 12,
    }
    clock = FakeClock()
    timer = resume_timer(marker, clock=clock, now=lambda: maintenant)
    assert abs(timer.elapsed() - 300) < 1
    assert not timer.half_time_alerted
    assert not timer.end_alerted


def test_resume_timer_paused_keeps_the_accumulated_time():
    marker = {
        "paused": True,
        "accumulated": 500.0,
        "clock_start": "2026-01-01T00:00:00",
        "duration": 900,
        "mode": "program",
        "target_minutes": 15,
        "level": 12,
    }
    timer = resume_timer(marker, clock=FakeClock(), now=lambda: datetime(2030, 1, 1))
    assert timer.elapsed() == 500.0
    assert timer.half_time_alerted  # 500 >= 900 / 2


def test_resume_timer_near_the_end_sets_the_last_minute_alert():
    maintenant = datetime(2026, 11, 26, 10, 0, 0)
    debut = (maintenant - timedelta(seconds=870)).isoformat()
    marker = {
        "paused": False,
        "accumulated": 0.0,
        "clock_start": debut,
        "duration": 900,
        "mode": "program",
        "target_minutes": 15,
        "level": 12,
    }
    timer = resume_timer(marker, clock=FakeClock(), now=lambda: maintenant)
    assert timer.end_alerted


# -- classify_stale_marker --------------------------------------------------------


def test_classify_stale_marker_too_short_is_discarded():
    marker = {
        "duration": 900,
        "accumulated": 30,
        "mode": "program",
        "target_minutes": 15,
        "level": 12,
    }
    assert classify_stale_marker(marker) is None


def test_classify_stale_marker_uses_the_accumulated_time_not_the_target_duration():
    # Dead time while the app was closed must never be credited as pedaling
    # time: only `accumulated`, known to have actually elapsed, counts.
    marker = {
        "duration": 900,
        "accumulated": 300,
        "mode": "program",
        "target_minutes": 15,
        "level": 12,
    }
    result = classify_stale_marker(marker)
    assert result.minutes == 5
    assert result.session_type == "short"
    assert result.phases == [{"minutes": 5, "level": 12}]


def test_classify_stale_marker_builds_a_single_phase():
    marker = {
        "duration": 900,
        "accumulated": 900,
        "mode": "program",
        "target_minutes": 15,
        "level": 12,
    }
    result = classify_stale_marker(marker)
    assert result.minutes == 15
    assert result.session_type == "complete"
    assert result.phases == [{"minutes": 15, "level": 12}]


# -- marker_start -------------------------------------------------------------------


def test_marker_start_subtracts_the_accumulated_time():
    marker = {"clock_start": "2026-01-01T10:10:00", "accumulated": 300}
    assert marker_start(marker) == datetime(2026, 1, 1, 10, 5, 0)


# -- build_marker -------------------------------------------------------------------


def test_build_marker_running_uses_elapsed_not_the_stale_accumulated_field():
    """The regression itself: timer.accumulated only updates at a
    pause/resume boundary, so a marker built from it while running
    uninterrupted would stay frozen at whatever it was at session start
    (usually 0), undercounting real progress."""
    clock = FakeClock()
    timer = start_timer(
        duration=1200, mode="program", target_minutes=20, level=12, clock=clock
    )
    clock.advance(185)  # over 3 minutes, never paused: timer.accumulated == 0
    now = datetime(2026, 1, 1, 10, 3, 5)

    marker = build_marker(timer, now)

    assert marker["accumulated"] == 185
    assert marker["clock_start"] == now.isoformat()
    assert marker["paused"] is False
    assert marker["mode"] == "program"
    assert marker["duration"] == 1200
    assert marker["target_minutes"] == 20
    assert marker["level"] == 12


def test_build_marker_paused_matches_the_frozen_accumulated():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    clock.advance(40)
    timer.toggle_pause()
    marker = build_marker(timer, datetime(2026, 1, 1))
    assert marker["accumulated"] == 40
    assert marker["paused"] is True


def test_build_marker_defaults_now_to_the_real_clock():
    clock = FakeClock()
    timer = start_timer(
        duration=900, mode="program", target_minutes=15, level=12, clock=clock
    )
    marker = build_marker(timer)
    assert datetime.fromisoformat(marker["clock_start"])


def test_classify_stale_marker_credits_real_progress_after_a_periodic_marker_write():
    """End-to-end reproduction of the chantier 4c bug report: 3 minutes of
    uninterrupted pedaling, a marker built mid-session (as the periodic
    persist would), then a crash and a relaunch well past the planned
    duration. Before the fix this returned None (0 minutes credited)."""
    clock = FakeClock()
    timer = start_timer(
        duration=1200, mode="program", target_minutes=20, level=12, clock=clock
    )
    clock.advance(185)
    marker = build_marker(timer, datetime(2026, 1, 1, 10, 3, 5))

    # The app stays closed well past the planned end: dead time, must not
    # be credited as pedaling (classify_stale_marker only trusts accumulated).
    result = classify_stale_marker(marker)

    assert result is not None
    assert result.minutes == 3
    assert result.session_type == "short"


# -- day_changed -------------------------------------------------------------------


def test_day_changed_true_on_a_new_day():
    assert day_changed(date(2026, 1, 2), date(2026, 1, 1))


def test_day_changed_false_on_the_same_day():
    assert not day_changed(date(2026, 1, 1), date(2026, 1, 1))
