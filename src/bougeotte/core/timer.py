# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Pure session timer: pause, phases, automatic end, session-type
classification, resuming after an unplanned shutdown.

No I/O here (see data.py) and no GTK (see ui/): the clock is injected,
so this module tests without waiting for real time to pass.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .calculations import build_phases, kcal
from .data import Mode, PhaseDict, SessionMarker

Clock = Callable[[], float]


def classify_session_type(mode: Mode, minutes: float, target_minutes: float) -> str:
    """The session type to record, from the mode it was started in and how
    long it actually lasted. "gentle"/"free" always record under that same
    name; only "program" depends on whether it reached its target."""
    if mode in ("gentle", "free"):
        return mode
    if minutes >= target_minutes:
        return "complete"
    return "short"


@dataclass(frozen=True)
class TickResult:
    """What a single timer tick means for the display: how far along the
    session is, which one-off alerts just fired, and whether it just ended
    on its own."""

    elapsed: float
    half_time: bool
    last_minute: bool
    finished: bool


@dataclass(frozen=True)
class FinishedSession:
    """What to record for a session that just ended. `minutes` is 0 if it
    was too short to count (less than a minute): the caller should discard
    `phases` and `session_type` in that case instead of recording them."""

    minutes: int
    phases: list[PhaseDict]
    session_type: str


@dataclass
class Timer:
    """A running or paused session. `clock` is injectable so tests control
    the passage of time instead of waiting for it."""

    duration: float
    mode: Mode
    target_minutes: float
    level: int
    clock: Clock = time.monotonic
    paused: bool = False
    started_at: float = 0.0
    accumulated: float = 0.0
    half_time_alerted: bool = False
    end_alerted: bool = False
    phases: list[tuple[float, int]] = field(default_factory=list)
    phase_started_at: float = 0.0

    def elapsed(self) -> float:
        if self.paused:
            return self.accumulated
        return self.accumulated + self.clock() - self.started_at

    def change_level(self, level: int) -> None:
        """Automatic phase tracking: a level change mid-session closes the
        current phase and opens a new one."""
        if level == self.level:
            return
        elapsed = self.elapsed()
        self.phases.append((elapsed - self.phase_started_at, self.level))
        self.phase_started_at = elapsed
        self.level = level

    def toggle_pause(self) -> None:
        if self.paused:
            self.started_at = self.clock()
            self.paused = False
        else:
            self.accumulated = self.elapsed()
            self.paused = True

    def tick(self) -> TickResult:
        elapsed = self.elapsed()
        remaining = self.duration - elapsed
        half_time = not self.half_time_alerted and elapsed >= self.duration / 2
        if half_time:
            self.half_time_alerted = True
        last_minute = not self.end_alerted and self.duration > 120 and remaining <= 60
        if last_minute:
            self.end_alerted = True
        return TickResult(
            elapsed=elapsed,
            half_time=half_time,
            last_minute=last_minute,
            finished=remaining <= 0,
        )

    def finish(self, *, automatic: bool) -> FinishedSession:
        elapsed = self.duration if automatic else self.elapsed()
        minutes = round(elapsed / 60)
        if minutes < 1:
            return FinishedSession(minutes=0, phases=[], session_type="")
        segments = [*self.phases, (elapsed - self.phase_started_at, self.level)]
        phases = build_phases(segments, elapsed)
        session_type = classify_session_type(self.mode, minutes, self.target_minutes)
        return FinishedSession(
            minutes=minutes, phases=phases, session_type=session_type
        )

    def in_progress_kcal(self, weight: float) -> int:
        """Preview of the kcal, phase by phase, consistent with what will be
        recorded."""
        elapsed = self.elapsed()
        total = sum(
            kcal(duration_s / 60, level, weight) for duration_s, level in self.phases
        )
        return total + kcal((elapsed - self.phase_started_at) / 60, self.level, weight)


def build_marker(timer: Timer, now: datetime | None = None) -> SessionMarker:
    """Snapshot of a running or paused timer, fit to persist.

    Unlike `timer.accumulated` (only updated at a pause/resume boundary,
    stale the rest of the time a session runs uninterrupted), this always
    uses `timer.elapsed()`: the real elapsed time as of `now`, whatever
    the timer is doing right now. Calling this periodically while a
    session runs (not just at start/pause/resume) is what lets a crash
    mid-session still be classified correctly instead of registering 0
    minutes (see docs/internal/ROADMAP.md, chantier 4c).
    """
    now = now or datetime.now()
    return {
        "mode": timer.mode,
        "duration": timer.duration,
        "clock_start": now.isoformat(),
        "accumulated": timer.elapsed(),
        "paused": timer.paused,
        "target_minutes": timer.target_minutes,
        "level": timer.level,
    }


def start_timer(
    *,
    duration: float,
    mode: Mode,
    target_minutes: float,
    level: int,
    clock: Clock = time.monotonic,
) -> Timer:
    return Timer(
        duration=duration,
        mode=mode,
        target_minutes=target_minutes,
        level=level,
        clock=clock,
        started_at=clock(),
    )


def marker_elapsed(marker: SessionMarker, now: datetime) -> float:
    """Elapsed time of a persisted session marker, counting time passed
    while the app was closed."""
    if marker["paused"]:
        return marker["accumulated"]
    start = datetime.fromisoformat(marker["clock_start"])
    return marker["accumulated"] + (now - start).total_seconds()


def is_marker_stale(marker: SessionMarker, now: datetime) -> bool:
    """True if the session would already be over (the timer would have
    rung on its own) by `now`."""
    return marker_elapsed(marker, now) >= marker["duration"]


def resume_timer(
    marker: SessionMarker,
    clock: Clock = time.monotonic,
    now: Callable[[], datetime] = datetime.now,
) -> Timer:
    """Rebuilds a Timer from a persisted marker, after an unplanned
    shutdown."""
    paused = marker["paused"]
    accumulated = marker["accumulated"] if paused else marker_elapsed(marker, now())
    timer = Timer(
        duration=marker["duration"],
        mode=marker["mode"],
        target_minutes=marker["target_minutes"],
        level=marker["level"],
        clock=clock,
        paused=paused,
        accumulated=accumulated,
        started_at=clock(),
    )
    elapsed = timer.elapsed()
    timer.half_time_alerted = elapsed >= timer.duration / 2
    timer.end_alerted = timer.duration > 120 and (timer.duration - elapsed) <= 60
    return timer


def classify_stale_marker(marker: SessionMarker) -> FinishedSession | None:
    """What to register when a persisted marker turns out to already be
    over (the app was closed, or crashed, while a session was running).

    Only `accumulated`, the time already accumulated as of the marker's last
    save point, counts: time elapsed since then while the app was not
    running is dead time, not pedaling time, and crediting it as if the
    target duration had been reached would register a fictional session
    (see docs/internal/ROADMAP.md, chantier 2b). None if the accumulated
    time is too short to count.
    """
    minutes = round(marker["accumulated"] / 60)
    if minutes < 1:
        return None
    session_type = classify_session_type(
        marker["mode"], minutes, marker["target_minutes"]
    )
    return FinishedSession(
        minutes=minutes,
        phases=[{"minutes": minutes, "level": marker["level"]}],
        session_type=session_type,
    )


def marker_start(marker: SessionMarker) -> datetime:
    """Best-known start of a persisted marker's session: its last resume
    point, minus whatever was already accumulated before it."""
    return datetime.fromisoformat(marker["clock_start"]) - timedelta(
        seconds=marker["accumulated"]
    )


def day_changed(today: date, displayed: date) -> bool:
    """True if `today` is not the day that was last displayed, meaning
    day-dependent state (today's session, this week's count) is stale."""
    return today != displayed


__all__ = [
    "FinishedSession",
    "TickResult",
    "Timer",
    "build_marker",
    "classify_session_type",
    "classify_stale_marker",
    "day_changed",
    "is_marker_stale",
    "marker_elapsed",
    "marker_start",
    "resume_timer",
    "start_timer",
]
