# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Loading, saving, validating and migrating data
(~/.local/share/bougeotte/).

No `gi` dependency: this module imports and tests on its own.

Typed data only past validation: PhaseDict/SessionDict/WeighingDict/AppData
describe the stored shape, and validate_and_normalize() is the one place
that turns untrusted JSON into them. `Any` only appears at that JSON
boundary (the raw result of json.loads, before it has been checked);
everything built from it is a real TypedDict.
"""

from __future__ import annotations

import contextlib
import ctypes
import ctypes.util
import gettext
import json
import locale
import logging
import os
import time
import uuid
from datetime import datetime
from gettext import gettext as _
from pathlib import Path
from typing import Any, Literal, TypedDict

# Binds the translation domain as a side effect of importing this module,
# not inside a function: calculations.py imports from here before building
# its own module-level translated constants (WEEKDAYS, PRAISE...), so this
# must already be done by the time that import returns, not merely "early
# in main()" (too late for anything evaluated once at import time).
_LOCALE_DIR = Path(__file__).resolve().parent.parent / "locale"
with contextlib.suppress(locale.Error):
    locale.setlocale(locale.LC_ALL, "")
gettext.bindtextdomain("bougeotte", str(_LOCALE_DIR))
gettext.textdomain("bougeotte")


def _bind_native_translation_domain() -> None:
    """Python's gettext module is a pure Python reimplementation: it never
    calls the real C library, so it has no effect on GtkBuilder's own
    translation of translatable="yes" .ui properties, which goes through
    glibc's gettext() directly. Binding the domain there too, via ctypes,
    is what makes those strings respect the locale; if libc can't be found
    this way (non-glibc system), ui/ still works, just without translating
    the .ui files' text."""
    with contextlib.suppress(OSError, AttributeError):
        libc_name = ctypes.util.find_library("c")
        if libc_name:
            libc = ctypes.CDLL(libc_name)
            libc.bindtextdomain(b"bougeotte", str(_LOCALE_DIR).encode())
            libc.textdomain(b"bougeotte")


_bind_native_translation_domain()

_SHARE = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
DATA_DIR = _SHARE / "bougeotte"
DATA_FILE = DATA_DIR / "data.json"
OLD_DATA_DIR = _SHARE / "pedale"
STATE_DIR = (
    Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    / "bougeotte"
)
SESSION_FILE = STATE_DIR / "session_en_cours.json"


LOG = logging.getLogger("bougeotte")


def configure_logging() -> None:
    """Logs to ~/.local/state/bougeotte/bougeotte.log (silently does
    nothing if that fails)."""
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(STATE_DIR / "bougeotte.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        LOG.addHandler(handler)
        LOG.setLevel(logging.INFO)
    except OSError:
        pass


LEVEL_MIN, LEVEL_MAX = 0, 16
DEFAULT_WEIGHT = 70
CURRENT_VERSION = 3


class PhaseDict(TypedDict):
    """One contiguous stretch of a session at a single level."""

    minutes: int
    level: int


class SessionDict(TypedDict):
    date: str
    id: str
    phases: list[PhaseDict]
    type: str


class WeighingDict(TypedDict):
    date: str
    id: str
    weight: float


class AppData(TypedDict):
    """The full shape of data.json (format v3), once validated."""

    version: int
    weighings: list[WeighingDict]
    sessions: list[SessionDict]
    weighing_reminder: bool
    last_weighing_reminder: str | None
    session_reminder: bool
    last_session_reminder: str | None
    program_start: str | None


Mode = Literal["program", "gentle", "free"]
"""The kind of session a Timer was started in: "program" can finish
"complete" or "short" depending on how long it actually lasted; "gentle"
and "free" always record under that same name (see
core.timer.classify_session_type)."""


class SessionMarker(TypedDict):
    """A running or paused session, persisted so it can survive a crash or
    an unplanned shutdown (see write_session_marker/read_session_marker)."""

    mode: Mode
    duration: float
    clock_start: str
    accumulated: float
    paused: bool
    target_minutes: float
    level: int


def generate_id() -> str:
    """A short identifier, stable for the lifetime of a session or
    weighing: dates alone can collide (two entries on the same day)."""
    return uuid.uuid4().hex[:8]


def empty_data() -> AppData:
    return {
        "version": CURRENT_VERSION,
        "weighings": [],
        "sessions": [],
        "weighing_reminder": False,
        "last_weighing_reminder": None,
        "session_reminder": False,
        "last_session_reminder": None,
        "program_start": None,
    }


def save(data: AppData) -> None:
    """Writes the data durably. May raise OSError (full disk, read-only
    mount...). fsync on both the file and its directory: without it, a
    power loss right after a write can leave an empty or half-written
    file, or even lose the rename, despite the write-then-replace
    sequence."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    os.chmod(DATA_DIR, 0o700)
    tmp = DATA_FILE.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2))
        f.flush()
        os.fsync(f.fileno())
    # os.open's mode above is subject to the process umask; chmod sets the
    # exact permissions regardless (the file contains the user's weight).
    os.chmod(tmp, 0o600)
    os.replace(tmp, DATA_FILE)
    dir_fd = os.open(DATA_DIR, os.O_RDONLY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def try_save(data: AppData) -> OSError | None:
    """Tries to save without raising. Returns the OSError encountered, or
    None."""
    try:
        save(data)
        return None
    except OSError as exc:
        LOG.error("Failed to save: %s", exc)
        return exc


def migrate_old_folder() -> None:
    """Moves data from the old name (Pédale) to the new one (Bougeotte)."""
    if not DATA_DIR.exists() and OLD_DATA_DIR.exists():
        DATA_DIR.parent.mkdir(parents=True, exist_ok=True)
        OLD_DATA_DIR.rename(DATA_DIR)


# -- migrations --------------------------------------------------------------
#
# Legacy format fields ("seances", "pesees", "poids", "niveau"...) are the
# historical v1/v2 keys as they exist on disk, not current code style: they
# describe what old files actually contain, so they stay French. The input
# of each migration is untrusted JSON (the json.loads frontier), hence the
# dict[str, Any]/Any typing here; validate_and_normalize() is what turns the
# result into a real AppData.


def migrate_v1_to_v2(raw: dict[str, Any]) -> dict[str, Any]:
    """Converts the v1 format (a single weight, a session is a single
    level) to v2 (weight history, sessions split into phases). Badges are
    no longer stored: they are recomputed from the stats (see
    current_badges)."""
    weight = raw.get("poids", DEFAULT_WEIGHT)
    if not isinstance(weight, (int, float)) or isinstance(weight, bool):
        weight = DEFAULT_WEIGHT
    v1_sessions = raw.get("seances", [])
    if not isinstance(v1_sessions, list):
        raise ValueError("invalid sessions")
    dates = [s["date"] for s in v1_sessions if isinstance(s, dict) and "date" in s]
    first_date = (
        min(dates) if dates else datetime.now().replace(microsecond=0).isoformat()
    )
    v2_sessions = []
    for s in v1_sessions:
        if (
            not isinstance(s, dict)
            or not {"date", "minutes", "niveau", "type"} <= s.keys()
        ):
            raise ValueError("incomplete v1 session")
        v2_sessions.append(
            {
                "date": s["date"],
                "phases": [{"minutes": s["minutes"], "niveau": s["niveau"]}],
                "type": s["type"],
            }
        )
    return {
        "version": 2,
        "pesees": [{"date": first_date, "poids": weight}],
        "seances": v2_sessions,
    }


SESSION_TYPE_TRANSLATIONS = {
    "complete": "complete",
    "douce": "gentle",
    "courte": "short",
    "libre": "free",
}


def _translate_session_type(v2_type: Any) -> str:
    if v2_type not in SESSION_TYPE_TRANSLATIONS:
        raise ValueError("unknown session type")
    return SESSION_TYPE_TRANSLATIONS[v2_type]


def _migrate_v2_phase(phase: Any) -> PhaseDict:
    if not isinstance(phase, dict) or not {"minutes", "niveau"} <= phase.keys():
        raise ValueError("incomplete phase")
    return {"minutes": phase["minutes"], "level": phase["niveau"]}


def migrate_v2_to_v3(raw: dict[str, Any]) -> AppData:
    """Converts the v2 format (French keys, no stable identifier) to v3
    (English keys, a stable id for every session and weighing, and
    English session types: two entries sharing the same date could not be
    told apart before, and nothing used v3 yet when this ran, so
    translating the type values here was free)."""
    v2_weighings = raw.get("pesees", [])
    if not isinstance(v2_weighings, list):
        raise ValueError("invalid weighings")
    v2_sessions = raw.get("seances", [])
    if not isinstance(v2_sessions, list):
        raise ValueError("invalid sessions")
    weighings: list[WeighingDict] = []
    for w in v2_weighings:
        if not isinstance(w, dict) or not {"date", "poids"} <= w.keys():
            raise ValueError("incomplete weighing")
        weighings.append({"id": generate_id(), "date": w["date"], "weight": w["poids"]})
    sessions: list[SessionDict] = []
    for s in v2_sessions:
        if not isinstance(s, dict) or not {"date", "phases", "type"} <= s.keys():
            raise ValueError("incomplete session")
        phases = s["phases"]
        if not isinstance(phases, list):
            raise ValueError("invalid phases")
        sessions.append(
            {
                "id": generate_id(),
                "date": s["date"],
                "phases": [_migrate_v2_phase(phase) for phase in phases],
                "type": _translate_session_type(s["type"]),
            }
        )
    return {
        "version": 3,
        "weighings": weighings,
        "sessions": sessions,
        "weighing_reminder": raw.get("rappel_pesee", False),
        "last_weighing_reminder": raw.get("dernier_rappel_pesee"),
        "session_reminder": raw.get("rappel_seance", False),
        "last_session_reminder": raw.get("dernier_rappel_seance"),
        "program_start": raw.get("debut_programme"),
    }


# -- validation ---------------------------------------------------------------


def _is_valid_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _validate_whole_number(value: object, error: str) -> int:
    """Accepts an int, or a float with no fractional part (legacy files can
    hold either): both describe the same whole quantity. Rejecting the
    float form outright would needlessly refuse an otherwise valid file."""
    if isinstance(value, bool):
        raise ValueError(error)
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    raise ValueError(error)


def _validate_id(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("invalid id")
    return value


def _validate_date(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("invalid date")
    datetime.fromisoformat(value)
    return value


def _validate_weighing(w: object) -> WeighingDict:
    if not isinstance(w, dict) or not {"id", "date", "weight"} <= w.keys():
        raise ValueError("incomplete weighing")
    if not _is_valid_number(w["weight"]) or w["weight"] <= 0:
        raise ValueError("non-numeric weight")
    return {
        "id": _validate_id(w["id"]),
        "date": _validate_date(w["date"]),
        "weight": float(w["weight"]),
    }


def _validate_weighings(weighings: object) -> list[WeighingDict]:
    if not isinstance(weighings, list):
        raise ValueError("invalid weighings")
    validated = [_validate_weighing(w) for w in weighings]
    validated.sort(key=lambda w: w["date"])
    return validated


def _validate_phase(phase: object) -> PhaseDict:
    if not isinstance(phase, dict) or not {"minutes", "level"} <= phase.keys():
        raise ValueError("incomplete phase")
    minutes = _validate_whole_number(phase["minutes"], "non-numeric minutes")
    if minutes <= 0:
        raise ValueError("non-numeric minutes")
    level = _validate_whole_number(phase["level"], "non-numeric level")
    if not LEVEL_MIN <= level <= LEVEL_MAX:
        raise ValueError("non-numeric level")
    return {"minutes": minutes, "level": level}


def _validate_session(s: object) -> SessionDict:
    if not isinstance(s, dict):
        raise ValueError("invalid session")
    if not {"id", "date", "phases", "type"} <= s.keys():
        raise ValueError("incomplete session")
    phases = s["phases"]
    if not isinstance(phases, list) or not phases:
        raise ValueError("invalid phases")
    if not isinstance(s["type"], str) or not s["type"]:
        raise ValueError("invalid session type")
    return {
        "id": _validate_id(s["id"]),
        "date": _validate_date(s["date"]),
        "phases": [_validate_phase(phase) for phase in phases],
        "type": s["type"],
    }


def _validate_sessions(sessions: object) -> list[SessionDict]:
    if not isinstance(sessions, list):
        raise ValueError("invalid sessions")
    validated = [_validate_session(s) for s in sessions]
    validated.sort(key=lambda s: s["date"])
    return validated


def _validate_optional_date(value: object) -> str | None:
    if value is None:
        return None
    return _validate_date(value)


def validate_and_normalize(data: object) -> AppData:
    """Checks the structure of the data (v3 format), raises ValueError if
    it is not what is expected. `data` is untrusted JSON (the frontier:
    whatever json.loads happened to return), hence the `object` typing;
    the return value is a real AppData."""
    if not isinstance(data, dict):
        raise ValueError("content is not a JSON object")
    weighing_reminder = data.get("weighing_reminder", False)
    if not isinstance(weighing_reminder, bool):
        raise ValueError("invalid weighing_reminder")
    session_reminder = data.get("session_reminder", False)
    if not isinstance(session_reminder, bool):
        raise ValueError("invalid session_reminder")
    return {
        "version": CURRENT_VERSION,
        "weighings": _validate_weighings(data.get("weighings", [])),
        "sessions": _validate_sessions(data.get("sessions", [])),
        "weighing_reminder": weighing_reminder,
        "last_weighing_reminder": _validate_optional_date(
            data.get("last_weighing_reminder")
        ),
        "session_reminder": session_reminder,
        "last_session_reminder": _validate_optional_date(
            data.get("last_session_reminder")
        ),
        "program_start": _validate_optional_date(data.get("program_start")),
    }


def backup_data_file(tag: str) -> Path | None:
    """Copies the current data file to a sibling file tagged `tag`, before
    it gets replaced (migration or import). Returns the backup path, or
    None if there was no current file to back up. May raise OSError."""
    if not DATA_FILE.exists():
        return None
    copy = DATA_FILE.with_name(f"data-{tag}-{int(time.time())}.json")
    copy.write_bytes(DATA_FILE.read_bytes())
    os.chmod(copy, 0o600)
    return copy


def is_first_launch() -> bool:
    """True once, the very first time this install has nothing to load:
    no current data file, and no old (Pedale) folder to migrate from
    either. Must be called before load(), which always leaves a data
    file behind (see below) and so would make every later call return
    False regardless of what was actually on disk at startup."""
    migrate_old_folder()
    return not DATA_FILE.exists()


def load() -> tuple[AppData, str | None]:
    """Returns (data, error message or None)."""
    migrate_old_folder()
    if not DATA_FILE.exists():
        data = empty_data()
        try_save(data)
        return data, None
    try:
        raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("content is not a JSON object")
        version = raw.get("version")
        if (
            isinstance(version, (int, float))
            and not isinstance(version, bool)
            and version > CURRENT_VERSION
        ):
            raise ValueError(f"unsupported future version {version}")
        migrated = "weighings" not in raw
        if migrated:
            # Backup is mandatory before a migration: if it fails (OSError),
            # the migration is abandoned instead of overwriting the file with
            # no safety net.
            if "pesees" in raw:
                backup_data_file("v2")
            else:
                backup_data_file("v1")
                raw = migrate_v1_to_v2(raw)
            raw = migrate_v2_to_v3(raw)
        data = validate_and_normalize(raw)
        if migrated:
            try_save(data)
        return data, None
    except (ValueError, KeyError, TypeError, OSError) as exc:
        LOG.warning("Invalid data file (%s), setting it aside", exc)
        copy = DATA_FILE.with_name(f"data-illisible-{int(time.time())}.json")
        try:
            # A copy, not a move: save() below replaces DATA_FILE outright
            # (os.replace does not care what, if anything, was there before),
            # so the original never needs to be removed first. If the copy
            # fails, the original is simply left where it was.
            copy.write_bytes(DATA_FILE.read_bytes())
            os.chmod(copy, 0o600)
        except OSError as backup_exc:
            LOG.error("Failed to back up the unreadable file: %s", backup_exc)
            return (
                empty_data(),
                _(
                    "Unreadable data file, could not keep a copy: nothing was "
                    "changed on disk."
                ),
            )
        data = empty_data()
        try_save(data)
        return (
            data,
            _("Unreadable data file, a copy is kept ({name})").format(name=copy.name),
        )


def export_to(path: Path, data: AppData) -> None:
    """Writes `data` as a human-readable JSON export, permissions 0600 (it
    contains the user's weight). May raise OSError."""
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(path, 0o600)


def import_from(path: Path) -> AppData:
    """Reads and validates an export; raises the same exceptions as load()
    would on a bad file. Does not touch the current data file."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("content is not a JSON object")
    if "weighings" not in raw:
        if "pesees" not in raw:
            raw = migrate_v1_to_v2(raw)
        raw = migrate_v2_to_v3(raw)
    return validate_and_normalize(raw)


# A marker file written in the old format (French keys) is translated on
# read, once: the file predates chantier 4c, so a session already running
# across this upgrade is not silently dropped. write_session_marker() never
# writes that shape again, so this path stops mattering once every such
# marker has been read at least once.
_OLD_MARKER_KEYS = {
    "mode",
    "duree",
    "debut_horloge",
    "cumul",
    "en_pause",
    "objectif_minutes",
    "niveau",
}

# Likewise for the mode value itself: markers written between chantier 4c's
# first two branches have English keys but still the original French mode
# ("programme"/"douce"/"libre"), never translated until now. Applied
# regardless of which key shape was read, so either vintage of marker ends
# up with the same, current Mode values.
_MODE_VALUE_TRANSLATIONS: dict[str, Mode] = {
    "program": "program",
    "programme": "program",
    "gentle": "gentle",
    "douce": "gentle",
    "free": "free",
    "libre": "free",
}


def _translate_mode(value: object) -> Mode | None:
    """None for anything that is not a recognized mode value (old or new):
    the caller treats that the same as any other malformed marker field,
    not something to paper over with a guessed value."""
    if isinstance(value, str) and value in _MODE_VALUE_TRANSLATIONS:
        return _MODE_VALUE_TRANSLATIONS[value]
    return None


def _translate_old_marker(raw: dict[str, Any]) -> SessionMarker | None:
    if not raw.keys() >= _OLD_MARKER_KEYS:
        return None
    mode = _translate_mode(raw["mode"])
    if mode is None:
        return None
    return {
        "mode": mode,
        "duration": raw["duree"],
        "clock_start": raw["debut_horloge"],
        "accumulated": raw["cumul"],
        "paused": raw["en_pause"],
        "target_minutes": raw["objectif_minutes"],
        "level": raw["niveau"],
    }


_NEW_MARKER_KEYS = {
    "mode",
    "duration",
    "clock_start",
    "accumulated",
    "paused",
    "target_minutes",
    "level",
}


def _validate_marker(raw: object) -> SessionMarker | None:
    """None for anything that is not a recognizable marker (missing file,
    malformed JSON, unrelated content): callers treat that the same as "no
    session in progress", never as an error to surface."""
    if not isinstance(raw, dict):
        return None
    if raw.keys() >= _NEW_MARKER_KEYS:
        mode = _translate_mode(raw["mode"])
        if mode is None:
            return None
        return {
            "mode": mode,
            "duration": raw["duration"],
            "clock_start": raw["clock_start"],
            "accumulated": raw["accumulated"],
            "paused": raw["paused"],
            "target_minutes": raw["target_minutes"],
            "level": raw["level"],
        }
    return _translate_old_marker(raw)


def write_session_marker(marker: SessionMarker) -> None:
    """Writes the marker atomically (temporary file, fsync, replace), the
    same method as save(): called periodically while a session runs (see
    core.timer.build_marker), not just at start/pause/resume, so a
    half-written marker must never be left behind for a crash to read."""
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = SESSION_FILE.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(marker))
            f.flush()
            os.fsync(f.fileno())
        # os.open's mode above is subject to the process umask; chmod sets
        # the exact permissions regardless (the marker holds the session's
        # level and duration while it runs).
        os.chmod(tmp, 0o600)
        os.replace(tmp, SESSION_FILE)
        dir_fd = os.open(STATE_DIR, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError as exc:
        LOG.warning("Failed to write the session marker: %s", exc)


def clear_session_marker() -> None:
    try:
        SESSION_FILE.unlink(missing_ok=True)
    except OSError as exc:
        LOG.warning("Failed to remove the session marker: %s", exc)


def read_session_marker() -> SessionMarker | None:
    try:
        raw = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return _validate_marker(raw)


__all__ = [
    "CURRENT_VERSION",
    "DATA_DIR",
    "DATA_FILE",
    "DEFAULT_WEIGHT",
    "LEVEL_MAX",
    "LEVEL_MIN",
    "LOG",
    "OLD_DATA_DIR",
    "SESSION_FILE",
    "SESSION_TYPE_TRANSLATIONS",
    "STATE_DIR",
    "AppData",
    "Mode",
    "PhaseDict",
    "SessionDict",
    "SessionMarker",
    "WeighingDict",
    "backup_data_file",
    "clear_session_marker",
    "configure_logging",
    "empty_data",
    "export_to",
    "generate_id",
    "import_from",
    "is_first_launch",
    "load",
    "migrate_old_folder",
    "migrate_v1_to_v2",
    "migrate_v2_to_v3",
    "read_session_marker",
    "save",
    "try_save",
    "validate_and_normalize",
    "write_session_marker",
]
