# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Pure calculations: program, kcal, badges, reminders, phases, weight
trend, and recording a finished session.

No I/O here (see data.py) and no GTK (see ui/): this module imports and
tests on its own, without touching disk. Stored data (sessions, phases,
weighings) stays the TypedDicts defined in data.py; everything computed
here instead (today's session, stats, a weight-trend point, a badge) is a
frozen dataclass, never stored.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from gettext import gettext as _

from .data import (
    DEFAULT_WEIGHT,
    AppData,
    PhaseDict,
    SessionDict,
    WeighingDict,
    generate_id,
)

PROGRAM = [
    (15, 12, _("11 to 12")),
    (20, 12, "12"),
    (25, 13, _("12 to 13")),
    (30, 13, "13"),
]
MAINTENANCE = (30, 13, "13")
SESSIONS_PER_WEEK = 3
GENTLE_MINUTES = 5
GENTLE_LEVEL = 10


WEEKDAYS = [_("Mon."), _("Tue."), _("Wed."), _("Thu."), _("Fri."), _("Sat."), _("Sun.")]
MONTHS = [
    _("Jan."),
    _("Feb."),
    _("Mar."),
    _("Apr."),
    _("May"),
    _("Jun."),
    _("Jul."),
    _("Aug."),
    _("Sep."),
    _("Oct."),
    _("Nov."),
    _("Dec."),
]


SESSION_TYPES = {
    "complete": ("🚴", _("Program session")),
    "gentle": ("🫶", _("Gentle session")),
    "short": ("⏸️", _("Short session")),
    "free": ("🚲", _("Free pedaling")),
}
# Program sessions (as opposed to gentle or free sessions): only they
# trigger the next day's rest advice.
INTENSE_TYPES = {"complete", "short"}


PRAISE = {
    "complete": [
        _("Session done! Your future self says thanks."),
        _("One more in the bag."),
        _("You got on the bike, that was the hard part."),
        _("Well done. Go drink a big glass of water."),
        _("Little by little, it adds up."),
        _("Nice, that's exactly how it works."),
    ],
    "gentle": [
        _("5 minutes on a tired day is a real win."),
        _("You kept the habit going, that's what counts."),
        _("Slowly but surely. Nice."),
    ],
    "short": [
        _("No big deal, it still counts."),
        _("You did what you could today, and that's just fine."),
        _("Noted. Next time, one level down."),
    ],
    "free": [
        _("Moving around is already good news."),
        _("Free pedaling recorded, nice."),
        _("Every minute counts, thank you."),
    ],
}


HALFWAY = [
    _("Halfway done!"),
    _("Halfway point. You've got this."),
    _("Already halfway, keep it up."),
]


@dataclass(frozen=True)
class Stats:
    total: int
    completed: int
    gentle: int
    minutes: int
    kcal: int
    this_week: int
    full_weeks: int


@dataclass(frozen=True)
class BadgeDef:
    id: str
    emoji: str
    name: str
    condition: str
    check: Callable[[Stats], bool]


BADGES: list[BadgeDef] = [
    BadgeDef(
        "first_session",
        "🌱",
        _("First pedal stroke"),
        _("1 session"),
        lambda st: st.total >= 1,
    ),
    BadgeDef(
        "habit",
        "🔥",
        _("Becoming a habit"),
        _("3 sessions"),
        lambda st: st.total >= 3,
    ),
    BadgeDef(
        "first_gentle",
        "🫶",
        _("Listening to your body"),
        _("1 gentle session"),
        lambda st: st.gentle >= 1,
    ),
    BadgeDef(
        "week1",
        "🥉",
        _("Week 1 done"),
        _("3 program sessions"),
        lambda st: st.completed >= 3,
    ),
    BadgeDef(
        "full_week",
        "📅",
        _("Full week"),
        _("3 sessions in the same week"),
        lambda st: st.full_weeks >= 1,
    ),
    BadgeDef(
        "one_hour",
        "⏱️",
        _("One hour on the clock"),
        _("60 minutes total"),
        lambda st: st.minutes >= 60,
    ),
    BadgeDef(
        "week2",
        "🥈",
        _("Week 2 done"),
        _("6 program sessions"),
        lambda st: st.completed >= 6,
    ),
    BadgeDef(
        "ten_sessions",
        "🔟",
        _("Ten sessions"),
        _("10 sessions"),
        lambda st: st.total >= 10,
    ),
    BadgeDef(
        "kcal",
        "⚡",
        _("1,000 kcal"),
        _("1,000 kcal total"),
        lambda st: st.kcal >= 1000,
    ),
    BadgeDef(
        "week3",
        "🥇",
        _("Week 3 done"),
        _("9 program sessions"),
        lambda st: st.completed >= 9,
    ),
    BadgeDef(
        "program_complete",
        "🏆",
        _("Program complete"),
        _("12 program sessions"),
        lambda st: st.completed >= 12,
    ),
    BadgeDef(
        "five_hours",
        "🚀",
        _("Five hours on the clock"),
        _("300 minutes total"),
        lambda st: st.minutes >= 300,
    ),
]


def session_date(session: SessionDict) -> datetime:
    return datetime.fromisoformat(session["date"])


def is_future_date(d: date, today: date | None = None) -> bool:
    return d > (today or date.today())


def kcal(minutes: float, level: float, weight: float) -> int:
    """Conservative estimate: MET between 4 (level 10) and 5.2 (level 16)."""
    met = max(3.0, 4.0 + 0.2 * (level - 10))
    return round(met * 3.5 * weight / 200 * minutes)


def session_minutes(session: SessionDict) -> int:
    return sum(phase["minutes"] for phase in session["phases"])


def session_levels(session: SessionDict) -> str:
    """Levels of the session, in order, without repeating a level identical
    to the previous one."""
    levels: list[int] = []
    for phase in session["phases"]:
        if not levels or levels[-1] != phase["level"]:
            levels.append(phase["level"])
    return " → ".join(str(level) for level in levels)


def weight_at_date(weighings: list[WeighingDict], d: datetime) -> float:
    """Last known weight at date d, or the oldest one if d predates all of
    them."""
    known = [w for w in weighings if datetime.fromisoformat(w["date"]) <= d]
    if known:
        return max(known, key=lambda w: w["date"])["weight"]
    if weighings:
        return min(weighings, key=lambda w: w["date"])["weight"]
    return DEFAULT_WEIGHT


def current_weight(data: AppData) -> float:
    return weight_at_date(data["weighings"], datetime.now())


def record_weighing(data: AppData, weight: float, when: datetime | None = None) -> None:
    """Adds a weighing, or replaces today's if there already is one."""
    when = when or datetime.now().replace(microsecond=0)
    day = when.date().isoformat()
    for w in data["weighings"]:
        if w["date"][:10] == day:
            w["weight"] = weight
            w["date"] = when.isoformat()
            return
    data["weighings"].append(
        {"id": generate_id(), "date": when.isoformat(), "weight": weight}
    )


def session_kcal(session: SessionDict, weighings: list[WeighingDict]) -> int:
    weight = weight_at_date(weighings, session_date(session))
    return sum(
        kcal(phase["minutes"], phase["level"], weight) for phase in session["phases"]
    )


@dataclass(frozen=True)
class WeightPoint:
    date: str
    weight: float


def weight_trend(weighings: list[WeighingDict], days: int = 7) -> list[WeightPoint]:
    """Rolling average over `days` days, computed at the date of each
    weighing (rather than the raw value of the day, which varies a lot from
    one day to the next)."""
    ordered = sorted(weighings, key=lambda w: w["date"])
    result = []
    for w in ordered:
        d = datetime.fromisoformat(w["date"])
        start = d - timedelta(days=days - 1)
        window = [
            q["weight"]
            for q in ordered
            if start <= datetime.fromisoformat(q["date"]) <= d
        ]
        result.append(WeightPoint(date=w["date"], weight=sum(window) / len(window)))
    return result


def should_remind_weighing(data: AppData, now: datetime | None = None) -> bool:
    """True if the reminder is on, no weighing has happened in 7 days (or
    ever: weight feeds the kcal estimate, so someone who never weighed in
    still needs the reminder), and we have not already reminded this
    week."""
    if not data.get("weighing_reminder"):
        return False
    now = now or datetime.now()
    if data["weighings"]:
        last_weighing = max(data["weighings"], key=lambda w: w["date"])
        if (now - datetime.fromisoformat(last_weighing["date"])).days < 7:
            return False
    last_reminder = data.get("last_weighing_reminder")
    return not (
        last_reminder and (now - datetime.fromisoformat(last_reminder)).days < 7
    )


def should_remind_session(
    data: AppData, now: datetime | None = None, days: int = 4
) -> bool:
    """True if the reminder is on, no intense session has happened in
    `days` days, and we have not already reminded recently."""
    if not data.get("session_reminder"):
        return False
    intense = [s for s in data["sessions"] if s["type"] in INTENSE_TYPES]
    if not intense:
        return False
    now = now or datetime.now()
    last = max(intense, key=lambda s: s["date"])
    if (now - datetime.fromisoformat(last["date"])).days < days:
        return False
    last_reminder = data.get("last_session_reminder")
    if not last_reminder:
        return True
    return (now - datetime.fromisoformat(last_reminder)).days >= days


def build_phases(segments: list[tuple[float, int]], elapsed: float) -> list[PhaseDict]:
    """segments: non-empty list of (duration in seconds, level), in order.
    elapsed: total elapsed time in seconds, with round(elapsed / 60) >= 1.
    Returns the phases in whole minutes, whose sum equals round(elapsed / 60)."""
    total = round(elapsed / 60)
    phases: list[PhaseDict] = []
    remaining = total
    for i, (duration_s, level) in enumerate(segments):
        minutes = (
            remaining
            if i == len(segments) - 1
            else min(round(duration_s / 60), remaining)
        )
        if minutes > 0:
            phases.append({"minutes": minutes, "level": level})
            remaining -= minutes
    return phases


def completed_count(sessions: list[SessionDict]) -> int:
    return sum(1 for s in sessions if s["type"] == "complete")


def completed_program_count(
    sessions: list[SessionDict], since: str | None = None
) -> int:
    """Completed sessions since `since` (see "restart the program").
    Without a restart date, equivalent to completed_count() over the whole
    history."""
    return completed_count([s for s in sessions if since is None or s["date"] >= since])


@dataclass(frozen=True)
class TodaysSession:
    title: str
    week: int
    number: int
    minutes: int
    level: int
    level_range: str
    maintenance: bool
    note: str


def todays_session(
    sessions: list[SessionDict], since: str | None = None
) -> TodaysSession:
    """since: ISO date from which to count program sessions (see "restart
    the program"). Does not change the rest advice, which always looks at
    the very last session, whatever its date."""
    n = completed_program_count(sessions, since)
    week = n // SESSIONS_PER_WEEK
    number = n % SESSIONS_PER_WEEK + 1
    if week < len(PROGRAM):
        minutes, level, level_range = PROGRAM[week]
        title = _("Week {week} · session {number}/{total}").format(
            week=week + 1, number=number, total=SESSIONS_PER_WEEK
        )
        maintenance = False
        note = ""
    else:
        minutes, level, level_range = MAINTENANCE
        title = _("Maintenance")
        maintenance = True
        note = _(
            "Once a week, you can try intervals: 2 min at level 14 then "
            "3 min at level 11, 4 times."
        )
    intense = [s for s in sessions if s["type"] in INTENSE_TYPES]
    if intense and intense[-1]["type"] == "short":
        level = max(GENTLE_LEVEL, level - 1)
        note = _(
            "One level lower than planned, because the last session was cut short."
        )
    return TodaysSession(
        title=title,
        week=week + 1,
        number=number,
        minutes=minutes,
        level=level,
        level_range=level_range,
        maintenance=maintenance,
        note=note,
    )


def stats(sessions: list[SessionDict], weighings: list[WeighingDict]) -> Stats:
    by_week: dict[tuple[int, int], int] = {}
    for s in sessions:
        iso = session_date(s).isocalendar()
        key = (iso[0], iso[1])
        by_week[key] = by_week.get(key, 0) + 1
    today = date.today().isocalendar()
    return Stats(
        total=len(sessions),
        completed=completed_count(sessions),
        gentle=sum(1 for s in sessions if s["type"] == "gentle"),
        minutes=sum(session_minutes(s) for s in sessions),
        kcal=sum(session_kcal(s, weighings) for s in sessions),
        this_week=by_week.get((today[0], today[1]), 0),
        full_weeks=sum(1 for v in by_week.values() if v >= SESSIONS_PER_WEEK),
    )


def message_of_the_day(sessions: list[SessionDict], today: date | None = None) -> str:
    today = today or date.today()
    if not sessions:
        return _("🚴 This is a good time for a first session.")
    days = [session_date(s).date() for s in sessions]
    if today in days:
        return _("✅ Today's session done. Nice!")
    yesterday = today - timedelta(days=1)
    if any(
        session_date(s).date() == yesterday and s["type"] in INTENSE_TYPES
        for s in sessions
    ):
        return _(
            "😴 A rest day is recommended. A gentle session is still fine "
            "if you feel like it."
        )
    return _("🚴 It's a good day to pedal.")


def current_badges(data: AppData) -> list[BadgeDef]:
    """Unlocked badges, recomputed from the stats (nothing is stored:
    undoing a session removes them right away if the conditions are no
    longer met)."""
    st = stats(data["sessions"], data["weighings"])
    return [b for b in BADGES if b.check(st)]


@dataclass(frozen=True)
class RecordedSession:
    """What recording a session changes, for the caller to render. Only
    `session` is new state (already appended to data["sessions"]);
    everything else is derived, nothing extra is stored."""

    session: SessionDict
    kcal: int
    message: str
    new_badges: list[BadgeDef]


def _session_recorded_message(
    before: TodaysSession,
    after: TodaysSession,
    session_type: str,
    choose_praise: Callable[[list[str]], str],
) -> str:
    """The week/program-complete message when this session closes out a
    week, a random praise line otherwise."""
    if (
        session_type == "complete"
        and not before.maintenance
        and before.number == SESSIONS_PER_WEEK
    ):
        if after.maintenance:
            return _("🎉 4-week program complete! Huge.")
        return _("🎉 Week {week} done! Next step: {minutes} minutes.").format(
            week=before.week, minutes=after.minutes
        )
    return choose_praise(PRAISE[session_type])


def record_session(
    data: AppData,
    phases: list[PhaseDict],
    session_type: str,
    when: datetime | None = None,
    *,
    choose_praise: Callable[[list[str]], str] = random.choice,
) -> RecordedSession:
    """Appends a session to `data["sessions"]` and reports what changed:
    the encouragement message to show, and any badge newly unlocked by it.
    `choose_praise` is injectable so tests do not depend on randomness."""
    before = todays_session(data["sessions"], data.get("program_start"))
    before_badge_ids = {b.id for b in current_badges(data)}
    when = when or datetime.now()
    session: SessionDict = {
        "id": generate_id(),
        "date": when.replace(microsecond=0).isoformat(),
        "phases": phases,
        "type": session_type,
    }
    data["sessions"].append(session)
    after = todays_session(data["sessions"], data.get("program_start"))
    message = _session_recorded_message(before, after, session_type, choose_praise)
    after_badges = current_badges(data)
    new_badges = [b for b in after_badges if b.id not in before_badge_ids]
    return RecordedSession(
        session=session,
        kcal=session_kcal(session, data["weighings"]),
        message=message,
        new_badges=new_badges,
    )


def format_number(n: float) -> str:
    return f"{n:,}".replace(",", " ")


def format_time(seconds: float) -> str:
    s = math.ceil(max(0, seconds))
    return f"{s // 60:02d}:{s % 60:02d}"


def format_date(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"


__all__ = [
    "BADGES",
    "GENTLE_LEVEL",
    "GENTLE_MINUTES",
    "HALFWAY",
    "INTENSE_TYPES",
    "MAINTENANCE",
    "MONTHS",
    "PRAISE",
    "PROGRAM",
    "SESSIONS_PER_WEEK",
    "SESSION_TYPES",
    "WEEKDAYS",
    "BadgeDef",
    "RecordedSession",
    "Stats",
    "TodaysSession",
    "WeightPoint",
    "build_phases",
    "completed_count",
    "completed_program_count",
    "current_badges",
    "current_weight",
    "format_date",
    "format_number",
    "format_time",
    "is_future_date",
    "kcal",
    "message_of_the_day",
    "record_session",
    "record_weighing",
    "session_date",
    "session_kcal",
    "session_levels",
    "session_minutes",
    "should_remind_session",
    "should_remind_weighing",
    "stats",
    "todays_session",
    "weight_at_date",
    "weight_trend",
]
