# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Migrations tested against one example data file per format version
(tests/data/formats/v1, v2, v3), on top of the hand-built dicts in
test_data.py. Each fixture is its own independent example, not a shared
history across versions."""

import json
from datetime import datetime
from pathlib import Path

from bougeotte.core.calculations import format_number, kcal, session_minutes, stats

FORMATS_DIR = Path(__file__).parent / "data" / "formats"


def _load_fixture(isolated_app, version):
    isolated_app.DATA_DIR.mkdir(parents=True, exist_ok=True)
    fixture = (FORMATS_DIR / version / "example.json").read_text(encoding="utf-8")
    isolated_app.DATA_FILE.write_text(fixture, encoding="utf-8")
    return isolated_app.load()


def test_v1_fixture_migrates_to_the_current_version(isolated_app):
    data, error = _load_fixture(isolated_app, "v1")
    assert error is None
    assert data["version"] == isolated_app.CURRENT_VERSION
    assert len(data["sessions"]) == 2
    assert len(data["weighings"]) == 1
    assert data["weighings"][0]["weight"] == 78
    assert all(s["id"] for s in data["sessions"])
    assert list(isolated_app.DATA_DIR.glob("data-v1-*.json"))


def test_v2_fixture_migrates_to_the_current_version(isolated_app):
    data, error = _load_fixture(isolated_app, "v2")
    assert error is None
    assert data["version"] == isolated_app.CURRENT_VERSION
    assert len(data["sessions"]) == 2
    assert len(data["weighings"]) == 2
    assert data["sessions"][1]["phases"] == [
        {"minutes": 10, "level": 11},
        {"minutes": 5, "level": 9},
    ]
    assert data["weighing_reminder"] is True
    assert all(s["id"] for s in data["sessions"])
    assert all(w["id"] for w in data["weighings"])
    assert list(isolated_app.DATA_DIR.glob("data-v2-*.json"))


def test_v3_fixture_loads_unchanged(isolated_app):
    data, error = _load_fixture(isolated_app, "v3")
    assert error is None
    assert data["version"] == 3
    assert data["weighings"][0]["id"] == "a1b2c3d4"
    assert data["sessions"][0]["id"] == "11112222"
    # already current: no migration, so no backup of any kind
    assert not list(isolated_app.DATA_DIR.glob("data-v1-*.json"))
    assert not list(isolated_app.DATA_DIR.glob("data-v2-*.json"))


# -- stats must survive a migration unchanged -----------------------------------
#
# Found on a real (user-provided, never committed) v2 file: session_minutes()
# used float() to satisfy mypy, which silently turned whole-number minutes
# into floats. A plain `==` comparison never catches this (15 == 15.0 in
# Python); only looking at the formatted text, or the type itself, does.


def _weight_at(weighings, d, date_key, weight_key):
    known = [w for w in weighings if datetime.fromisoformat(w[date_key]) <= d]
    if known:
        return max(known, key=lambda w: w[date_key])[weight_key]
    if weighings:
        return min(weighings, key=lambda w: w[date_key])[weight_key]
    return 70


def _v1_summary(raw):
    """Reference summary computed directly on a v1 dict (its own flat
    shape, one implicit phase per session), independent of core/."""
    weight = raw["poids"]
    sessions = raw["seances"]
    total_minutes = sum(s["minutes"] for s in sessions)
    total_kcal = sum(kcal(s["minutes"], s["niveau"], weight) for s in sessions)
    dates = sorted(s["date"] for s in sessions)
    return {
        "count": len(sessions),
        "minutes": total_minutes,
        "kcal": total_kcal,
        "first": dates[0] if dates else None,
        "last": dates[-1] if dates else None,
        "weighings_count": 1,
    }


def _v2_summary(raw):
    """Reference summary computed directly on a v2 dict (French keys),
    independent of core/."""
    weighings = raw["pesees"]
    sessions = raw["seances"]
    total_minutes = 0
    total_kcal = 0
    for s in sessions:
        d = datetime.fromisoformat(s["date"])
        w = _weight_at(weighings, d, "date", "poids")
        for ph in s["phases"]:
            total_minutes += ph["minutes"]
            total_kcal += kcal(ph["minutes"], ph["niveau"], w)
    dates = sorted(s["date"] for s in sessions)
    return {
        "count": len(sessions),
        "minutes": total_minutes,
        "kcal": total_kcal,
        "first": dates[0] if dates else None,
        "last": dates[-1] if dates else None,
        "weighings_count": len(weighings),
    }


def _v3_summary(data):
    """Same shape as _v1_summary()/_v2_summary(), computed through the
    real core/ functions this time, on the migrated data."""
    sessions, weighings = data["sessions"], data["weighings"]
    st = stats(sessions, weighings)
    dates = sorted(s["date"] for s in sessions)
    return {
        "count": st.total,
        "minutes": st.minutes,
        "kcal": st.kcal,
        "first": dates[0] if dates else None,
        "last": dates[-1] if dates else None,
        "weighings_count": len(weighings),
    }


def test_v1_fixture_stats_match_before_and_after_migration(isolated_app):
    raw = json.loads((FORMATS_DIR / "v1" / "example.json").read_text(encoding="utf-8"))
    before = _v1_summary(raw)
    data, error = _load_fixture(isolated_app, "v1")
    assert error is None
    after = _v3_summary(data)
    assert before == after
    assert type(after["minutes"]) is int, (
        f"minutes must stay a whole number, got {after['minutes']!r} "
        f"(shown as {format_number(after['minutes'])!r})"
    )


def test_v2_fixture_stats_match_before_and_after_migration(isolated_app):
    raw = json.loads((FORMATS_DIR / "v2" / "example.json").read_text(encoding="utf-8"))
    before = _v2_summary(raw)
    data, error = _load_fixture(isolated_app, "v2")
    assert error is None
    after = _v3_summary(data)
    assert before == after
    assert type(after["minutes"]) is int, (
        f"minutes must stay a whole number, got {after['minutes']!r} "
        f"(shown as {format_number(after['minutes'])!r})"
    )


def test_session_minutes_stays_a_whole_number():
    """The regression itself, isolated: session_minutes() must not turn
    whole-number minutes into a float (format_number() would then show a
    trailing ".0" the user never typed in)."""
    session = {"phases": [{"minutes": 15, "level": 12}, {"minutes": 10, "level": 9}]}
    assert type(session_minutes(session)) is int
    assert format_number(session_minutes(session)) == "25"
