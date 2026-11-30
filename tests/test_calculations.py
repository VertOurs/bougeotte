# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Tests for the pure calculations (no GTK import needed)."""

from datetime import date, datetime, timedelta

import bougeotte as app

# -- kcal and phases -----------------------------------------------------------


def test_kcal_grows_with_level_and_weight():
    assert app.kcal(15, 16, 80) > app.kcal(15, 10, 80)
    assert app.kcal(15, 12, 90) > app.kcal(15, 12, 70)


def test_session_kcal_adds_up_the_phases():
    session = {
        "date": "2026-01-05T10:00:00",
        "phases": [{"minutes": 15, "level": 12}, {"minutes": 10, "level": 10}],
        "type": "complete",
    }
    weighings = [{"date": "2026-01-01T00:00:00", "weight": 80}]
    expected = app.kcal(15, 12, 80) + app.kcal(10, 10, 80)
    assert app.session_kcal(session, weighings) == expected


def test_session_minutes_and_levels():
    session = {
        "date": "x",
        "phases": [
            {"minutes": 15, "level": 12},
            {"minutes": 10, "level": 12},
            {"minutes": 5, "level": 9},
        ],
        "type": "free",
    }
    assert app.session_minutes(session) == 30
    # consecutive identical levels are not repeated
    assert app.session_levels(session) == "12 → 9"


def test_build_phases_sum_equals_round_elapsed_over_60():
    segments = [(14 * 60, 12), (6 * 60 + 40, 10)]  # 14 + 6:40 = 20:40 -> round = 21
    elapsed = sum(d for d, _ in segments)
    phases = app.build_phases(segments, elapsed)
    assert sum(p["minutes"] for p in phases) == round(elapsed / 60)
    assert phases == [{"minutes": 14, "level": 12}, {"minutes": 7, "level": 10}]


def test_build_phases_single_segment():
    phases = app.build_phases([(900, 12)], 900)
    assert phases == [{"minutes": 15, "level": 12}]


def test_build_phases_drops_a_segment_too_short_to_round_to_a_minute():
    segments = [(10, 12), (900, 10)]  # first segment rounds down to 0 minutes
    phases = app.build_phases(segments, sum(d for d, _ in segments))
    assert phases == [{"minutes": 15, "level": 10}]


# -- weight and weighings -------------------------------------------------------


def test_weight_at_date_takes_the_last_known_one():
    weighings = [
        {"date": "2026-01-01T00:00:00", "weight": 80},
        {"date": "2026-02-01T00:00:00", "weight": 78},
    ]
    assert app.weight_at_date(weighings, datetime(2026, 1, 15)) == 80
    assert app.weight_at_date(weighings, datetime(2026, 3, 1)) == 78


def test_weight_at_date_before_everything_takes_the_oldest():
    weighings = [{"date": "2026-01-01T00:00:00", "weight": 80}]
    assert app.weight_at_date(weighings, datetime(2020, 1, 1)) == 80


def test_weight_at_date_without_weighing_returns_the_default():
    assert app.weight_at_date([], datetime(2026, 1, 1)) == app.DEFAULT_WEIGHT


def test_current_weight_uses_weight_at_date():
    data = {"weighings": [{"date": "2020-01-01T00:00:00", "weight": 77}]}
    assert app.current_weight(data) == 77


def test_weight_trend_smooths_an_isolated_spike():
    weighings = [
        {"date": "2026-02-01T08:00:00", "weight": 80},
        {"date": "2026-02-02T08:00:00", "weight": 84},
        {"date": "2026-02-03T08:00:00", "weight": 80},
    ]
    trend = app.weight_trend(weighings)
    assert abs(trend[2].weight - (80 + 84 + 80) / 3) < 1e-9
    assert all(abs(p.weight - 84) > 0.01 for p in trend)


def test_weight_trend_sorts_the_entries():
    weighings = [
        {"date": "2026-02-02T08:00:00", "weight": 84},
        {"date": "2026-02-01T08:00:00", "weight": 80},
    ]
    trend = app.weight_trend(weighings)
    assert [p.date for p in trend] == ["2026-02-01T08:00:00", "2026-02-02T08:00:00"]


def test_record_weighing_replaces_todays():
    data = {"weighings": []}
    when = datetime(2026, 1, 1, 8, 0, 0)
    app.record_weighing(data, 80, when)
    app.record_weighing(data, 81, when.replace(hour=20))
    assert len(data["weighings"]) == 1
    assert data["weighings"][0]["weight"] == 81


def test_record_weighing_adds_a_new_day_after_an_older_one():
    data = {"weighings": [{"date": "2026-01-01T08:00:00", "weight": 80}]}
    app.record_weighing(data, 79, datetime(2026, 1, 2, 8, 0, 0))
    assert len(data["weighings"]) == 2
    assert data["weighings"][1]["weight"] == 79


def test_record_weighing_assigns_a_stable_id():
    data = {"weighings": []}
    app.record_weighing(data, 80, datetime(2026, 1, 1))
    app.record_weighing(data, 79, datetime(2026, 1, 2))
    ids = {w["id"] for w in data["weighings"]}
    assert len(ids) == 2
    assert all(isinstance(i, str) and i for i in ids)


# -- program and sessions -------------------------------------------------------


def test_completed_program_count_without_filter_equals_completed_count():
    sessions = [
        {"date": "2026-01-01T10:00:00", "type": "complete"},
        {"date": "2026-01-03T10:00:00", "type": "complete"},
        {"date": "2026-01-05T10:00:00", "type": "gentle"},
    ]
    assert app.completed_program_count(sessions) == app.completed_count(sessions) == 2


def test_completed_program_count_filters_by_date():
    sessions = [
        {"date": "2026-01-01T10:00:00", "type": "complete"},
        {"date": "2026-01-03T10:00:00", "type": "complete"},
    ]
    assert app.completed_program_count(sessions, "2026-01-02T00:00:00") == 1


def test_todays_session_first_week():
    o = app.todays_session([])
    assert o.week == 1 and o.number == 1
    assert (o.minutes, o.level) == app.PROGRAM[0][:2]


def test_todays_session_after_restart_stays_in_week_1():
    sessions = [
        {"date": "2026-01-01T10:00:00", "type": "complete"},
        {"date": "2026-01-03T10:00:00", "type": "complete"},
        {"date": "2026-01-05T10:00:00", "type": "complete"},
    ]
    o = app.todays_session(sessions, since="2026-01-06T00:00:00")
    assert o.week == 1 and o.number == 1


def test_todays_session_lowers_the_level_after_a_short_session():
    sessions = [{"date": "2026-01-01T10:00:00", "type": "short"}]
    o = app.todays_session(sessions)
    assert "cut short" in o.note
    assert o.level < app.PROGRAM[0][1]


def test_todays_session_switches_to_maintenance_after_the_program():
    total = len(app.PROGRAM) * app.SESSIONS_PER_WEEK
    sessions = [
        {"date": f"2026-01-{i + 1:02d}T10:00:00", "type": "complete"}
        for i in range(total)
    ]
    o = app.todays_session(sessions)
    assert o.maintenance is True
    assert o.title == "Maintenance"
    assert (o.minutes, o.level) == app.MAINTENANCE[:2]


def test_message_of_the_day_variants():
    assert "first session" in app.message_of_the_day([])
    today = date(2026, 1, 10)
    done = [{"date": "2026-01-10T10:00:00", "type": "complete"}]
    assert "done" in app.message_of_the_day(done, today)
    yesterday_intense = [{"date": "2026-01-09T10:00:00", "type": "complete"}]
    assert "rest day" in app.message_of_the_day(yesterday_intense, today)
    older = [{"date": "2026-01-05T10:00:00", "type": "complete"}]
    assert "good day to pedal" in app.message_of_the_day(older, today)


# -- badges ---------------------------------------------------------------------


def test_current_badges_without_storage():
    data = app.empty_data()
    data["sessions"].append(
        {
            "date": "2026-01-01T10:00:00",
            "phases": [{"minutes": 15, "level": 12}],
            "type": "complete",
        }
    )
    assert "first_session" in {b.id for b in app.current_badges(data)}
    data["sessions"].pop()
    assert "first_session" not in {b.id for b in app.current_badges(data)}


# -- reminders ----------------------------------------------------------------


def test_should_remind_weighing():
    now = datetime(2026, 11, 26)
    data = {
        "weighing_reminder": True,
        "last_weighing_reminder": None,
        "weighings": [{"date": (now - timedelta(days=10)).isoformat(), "weight": 80}],
    }
    assert app.should_remind_weighing(data, now)
    data["weighing_reminder"] = False
    assert not app.should_remind_weighing(data, now)


def test_should_remind_weighing_never_weighed_in():
    # Weight feeds the kcal estimate, so someone who never weighed in still
    # needs the reminder: not weighing in is not a reason to stay silent.
    now = datetime(2026, 11, 26)
    data = {"weighing_reminder": True, "last_weighing_reminder": None, "weighings": []}
    assert app.should_remind_weighing(data, now)


def test_should_remind_weighing_no_spam():
    now = datetime(2026, 11, 26)
    last_reminder = (now - timedelta(days=1)).isoformat()
    data = {
        "weighing_reminder": True,
        "last_weighing_reminder": last_reminder,
        "weighings": [{"date": (now - timedelta(days=20)).isoformat(), "weight": 80}],
    }
    assert not app.should_remind_weighing(data, now)


def test_should_remind_weighing_false_if_weighed_recently():
    now = datetime(2026, 11, 26)
    data = {
        "weighing_reminder": True,
        "last_weighing_reminder": None,
        "weighings": [{"date": (now - timedelta(days=2)).isoformat(), "weight": 80}],
    }
    assert not app.should_remind_weighing(data, now)


def test_should_remind_session():
    now = datetime(2026, 11, 26)
    data = {
        "session_reminder": True,
        "last_session_reminder": None,
        "sessions": [
            {"date": (now - timedelta(days=5)).isoformat(), "type": "complete"}
        ],
    }
    assert app.should_remind_session(data, now)


def test_should_remind_session_off():
    data = {"session_reminder": False, "sessions": []}
    assert not app.should_remind_session(data)


def test_should_remind_session_no_intense_session_yet():
    data = {
        "session_reminder": True,
        "sessions": [{"date": "2026-01-01T10:00:00", "type": "gentle"}],
    }
    assert not app.should_remind_session(data)


def test_should_remind_session_false_if_recent():
    now = datetime(2026, 11, 26)
    data = {
        "session_reminder": True,
        "last_session_reminder": None,
        "sessions": [
            {"date": (now - timedelta(days=1)).isoformat(), "type": "complete"}
        ],
    }
    assert not app.should_remind_session(data, now)


def test_should_remind_session_true_after_the_last_reminder():
    now = datetime(2026, 11, 26)
    data = {
        "session_reminder": True,
        "last_session_reminder": (now - timedelta(days=10)).isoformat(),
        "sessions": [
            {"date": (now - timedelta(days=10)).isoformat(), "type": "complete"}
        ],
    }
    assert app.should_remind_session(data, now)


# -- formatting -----------------------------------------------------------------


def test_format_number_separates_thousands():
    assert app.format_number(1000) == "1 000"


def test_format_time_pads_minutes_and_seconds():
    assert app.format_time(65) == "01:05"


def test_format_date_includes_the_weekday():
    assert app.format_date(date(2026, 1, 1)) == "Thu. 1 Jan."


def test_todays_session_keeps_the_lower_level_after_a_gentle_session():
    sessions = [
        {"date": "2026-01-01T10:00:00", "type": "short"},
        {"date": "2026-01-02T10:00:00", "type": "gentle"},
    ]
    o = app.todays_session(sessions)
    assert "cut short" in o.note
    assert o.level < app.PROGRAM[0][1]


def test_is_future_date():
    today = date(2026, 11, 27)
    assert app.is_future_date(date(2026, 11, 28), today)
    assert not app.is_future_date(date(2026, 11, 26), today)
    assert not app.is_future_date(today, today)


# -- record_session ---------------------------------------------------------


def test_record_session_appends_and_returns_kcal():
    data = app.empty_data()
    phases = [{"minutes": 15, "level": 12}]
    when = datetime(2026, 1, 1, 10, 0, 0)
    result = app.record_session(data, phases, "complete", when)
    assert len(data["sessions"]) == 1
    assert data["sessions"][0]["phases"] == phases
    assert data["sessions"][0]["type"] == "complete"
    assert data["sessions"][0]["date"] == when.isoformat()
    assert result.session is data["sessions"][0]
    assert result.kcal == app.kcal(15, 12, app.DEFAULT_WEIGHT)


def test_record_session_defaults_to_now_when_no_date_is_given():
    data = app.empty_data()
    app.record_session(data, [{"minutes": 5, "level": 10}], "free")
    assert datetime.fromisoformat(data["sessions"][0]["date"])


def test_record_session_uses_the_injectable_praise_choice():
    data = app.empty_data()
    result = app.record_session(
        data,
        [{"minutes": 5, "level": 10}],
        "gentle",
        choose_praise=lambda choices: choices[0],
    )
    assert result.message == app.PRAISE["gentle"][0]


def test_record_session_reports_the_week_done_message():
    data = app.empty_data()
    for day in range(1, app.SESSIONS_PER_WEEK):
        app.record_session(
            data,
            [{"minutes": 15, "level": 12}],
            "complete",
            datetime(2026, 1, day, 10, 0, 0),
        )
    result = app.record_session(
        data,
        [{"minutes": 15, "level": 12}],
        "complete",
        datetime(2026, 1, app.SESSIONS_PER_WEEK, 10, 0, 0),
    )
    assert "Week 1 done" in result.message


def test_record_session_reports_the_program_complete_message():
    data = app.empty_data()
    total = len(app.PROGRAM) * app.SESSIONS_PER_WEEK
    start = datetime(2026, 1, 1, 10, 0, 0)
    for i in range(total):
        result = app.record_session(
            data, [{"minutes": 15, "level": 12}], "complete", start + timedelta(days=i)
        )
    assert "Huge" in result.message


def test_record_session_reports_newly_unlocked_badges():
    data = app.empty_data()
    result = app.record_session(
        data, [{"minutes": 15, "level": 12}], "complete", datetime(2026, 1, 1, 10, 0, 0)
    )
    assert "first_session" in {b.id for b in result.new_badges}


def test_record_session_does_not_repeat_an_already_unlocked_badge():
    data = app.empty_data()
    app.record_session(
        data, [{"minutes": 15, "level": 12}], "complete", datetime(2026, 1, 1, 10, 0, 0)
    )
    result = app.record_session(
        data, [{"minutes": 15, "level": 12}], "complete", datetime(2026, 1, 2, 10, 0, 0)
    )
    assert "first_session" not in {b.id for b in result.new_badges}
