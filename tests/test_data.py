# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Tests for load()/save() and the migrations. Always with isolated_app:
never touches the real ~/.local/share/bougeotte directory."""

import ctypes
import ctypes.util
import json
import stat

import pytest

import bougeotte as app
import bougeotte.core.data as data_module


def test_bind_native_translation_domain_without_libc(monkeypatch):
    monkeypatch.setattr(ctypes.util, "find_library", lambda _name: None)
    data_module._bind_native_translation_domain()  # must not raise


def test_bind_native_translation_domain_handles_a_missing_libc(monkeypatch):
    monkeypatch.setattr(ctypes.util, "find_library", lambda _name: "libc.so.6")

    def failing_cdll(_name):
        raise OSError("libc introuvable (simulé)")

    monkeypatch.setattr(ctypes, "CDLL", failing_cdll)
    data_module._bind_native_translation_domain()  # must not raise


class _FakeLibc:
    def __init__(self):
        self.calls = []

    def bindtextdomain(self, *args):
        self.calls.append(("bind", args))

    def textdomain(self, *args):
        self.calls.append(("domain", args))


def test_bind_native_translation_domain_calls_libc_when_found(monkeypatch):
    fake_libc = _FakeLibc()
    monkeypatch.setattr(ctypes.util, "find_library", lambda _name: "libc.so.6")
    monkeypatch.setattr(ctypes, "CDLL", lambda _name: fake_libc)
    data_module._bind_native_translation_domain()
    assert [call[0] for call in fake_libc.calls] == ["bind", "domain"]


def test_configure_logging_creates_a_log_file(isolated_app):
    isolated_app.configure_logging()
    assert (isolated_app.STATE_DIR / "bougeotte.log").exists()


def test_configure_logging_is_silent_if_it_fails(isolated_app, tmp_path):
    (tmp_path / "pas-un-dossier").write_text("x", encoding="utf-8")
    isolated_app.STATE_DIR = tmp_path / "pas-un-dossier" / "etat"
    isolated_app.configure_logging()  # must not raise


def test_write_session_marker_is_silent_if_it_fails(isolated_app, tmp_path):
    (tmp_path / "pas-un-dossier").write_text("x", encoding="utf-8")
    isolated_app.STATE_DIR = tmp_path / "pas-un-dossier" / "etat"
    isolated_app.write_session_marker(
        {
            "mode": "program",
            "duration": 900,
            "clock_start": "2026-01-01T10:00:00",
            "accumulated": 0.0,
            "paused": False,
            "target_minutes": 15,
            "level": 12,
        }
    )  # must not raise


def test_clear_session_marker_is_silent_if_it_fails(isolated_app, monkeypatch):
    isolated_app.STATE_DIR.mkdir(parents=True)
    isolated_app.SESSION_FILE.write_text("{}", encoding="utf-8")

    def failing_unlink(self, *, missing_ok=False):
        raise OSError("permission refusée (simulé)")

    monkeypatch.setattr(isolated_app.Path, "unlink", failing_unlink)
    isolated_app.clear_session_marker()  # must not raise


def test_migrate_old_folder_moves_the_old_directory(isolated_app):
    isolated_app.OLD_DATA_DIR.mkdir(parents=True)
    (isolated_app.OLD_DATA_DIR / "data.json").write_text("{}", encoding="utf-8")
    isolated_app.migrate_old_folder()
    assert not isolated_app.OLD_DATA_DIR.exists()
    assert (isolated_app.DATA_DIR / "data.json").exists()


def test_is_first_launch_true_with_nothing_on_disk(isolated_app):
    assert isolated_app.is_first_launch() is True


def test_is_first_launch_false_once_data_exists(isolated_app):
    isolated_app.load()
    assert isolated_app.is_first_launch() is False


def test_is_first_launch_false_after_migrating_the_old_folder(isolated_app):
    isolated_app.OLD_DATA_DIR.mkdir(parents=True)
    (isolated_app.OLD_DATA_DIR / "data.json").write_text("{}", encoding="utf-8")
    assert isolated_app.is_first_launch() is False


def test_load_creates_empty_data_if_absent(isolated_app):
    data, error = isolated_app.load()
    assert error is None
    assert data["version"] == 3
    assert data["weighings"] == []
    assert data["sessions"] == []
    assert isolated_app.DATA_FILE.exists()


def test_load_file_permissions(isolated_app):
    isolated_app.load()
    dir_mode = stat.S_IMODE(isolated_app.DATA_DIR.stat().st_mode)
    file_mode = stat.S_IMODE(isolated_app.DATA_FILE.stat().st_mode)
    assert dir_mode == 0o700
    assert file_mode == 0o600


def test_load_broken_json_is_set_aside(isolated_app):
    isolated_app.DATA_DIR.mkdir(parents=True)
    isolated_app.DATA_FILE.write_text("{ceci n'est pas du json", encoding="utf-8")
    data, error = isolated_app.load()
    assert error is not None
    assert data["sessions"] == []
    assert list(isolated_app.DATA_DIR.glob("data-illisible-*.json"))


def test_load_unexpected_structure_is_caught(isolated_app):
    isolated_app.DATA_DIR.mkdir(parents=True)
    for content in ("[]", "null", '{"seances": null}'):
        isolated_app.DATA_FILE.write_text(content, encoding="utf-8")
        data, error = isolated_app.load()
        assert error is not None
        assert data["version"] == 3


def test_migration_v1_to_v3_without_loss(isolated_app):
    isolated_app.DATA_DIR.mkdir(parents=True)
    v1 = {
        "version": 1,
        "poids": 80,
        "badges": ["premiere"],
        "seances": [
            {
                "date": "2026-01-01T10:00:00",
                "minutes": 15,
                "niveau": 12,
                "type": "complete",
            },
            {
                "date": "2026-01-03T10:00:00",
                "minutes": 20,
                "niveau": 13,
                "type": "complete",
            },
        ],
    }
    isolated_app.DATA_FILE.write_text(json.dumps(v1), encoding="utf-8")
    data, error = isolated_app.load()
    assert error is None
    assert data["version"] == 3
    assert len(data["sessions"]) == 2
    assert data["sessions"][0]["phases"] == [{"minutes": 15, "level": 12}]
    assert data["weighings"][0]["weight"] == 80
    assert "badges" not in data
    # stable ids, distinct even though two sessions could share a date
    ids = {s["id"] for s in data["sessions"]}
    assert len(ids) == 2
    # a single backup of the original must exist, tagged by its own version
    v1_copies = list(isolated_app.DATA_DIR.glob("data-v1-*.json"))
    assert len(v1_copies) == 1
    assert not list(isolated_app.DATA_DIR.glob("data-v2-*.json"))
    assert stat.S_IMODE(v1_copies[0].stat().st_mode) == 0o600
    old = json.loads(v1_copies[0].read_text(encoding="utf-8"))
    assert old == v1
    # the file on disk is now v3
    on_disk = json.loads(isolated_app.DATA_FILE.read_text(encoding="utf-8"))
    assert on_disk["version"] == 3


def test_migration_abandoned_if_the_backup_fails(isolated_app, monkeypatch):
    isolated_app.DATA_DIR.mkdir(parents=True)
    v1 = {
        "version": 1,
        "poids": 80,
        "badges": [],
        "seances": [
            {
                "date": "2026-01-01T10:00:00",
                "minutes": 15,
                "niveau": 12,
                "type": "complete",
            }
        ],
    }
    isolated_app.DATA_FILE.write_text(json.dumps(v1), encoding="utf-8")

    original_write_bytes = isolated_app.Path.write_bytes

    def failing_write_bytes(self, data):
        if self.name.startswith("data-v1-"):
            raise OSError("disque plein (simulé)")
        return original_write_bytes(self, data)

    monkeypatch.setattr(isolated_app.Path, "write_bytes", failing_write_bytes)
    _data, error = isolated_app.load()
    assert error is not None
    # the original v1 file is preserved intact under "illisible", nothing lost
    unreadable = list(isolated_app.DATA_DIR.glob("data-illisible-*.json"))
    assert len(unreadable) == 1
    assert json.loads(unreadable[0].read_text(encoding="utf-8")) == v1
    assert not list(isolated_app.DATA_DIR.glob("data-v1-*.json"))


def test_load_migrates_a_v2_file(isolated_app):
    isolated_app.DATA_DIR.mkdir(parents=True)
    v2 = {
        "version": 2,
        "pesees": [{"date": "2026-01-01T00:00:00", "poids": 80}],
        "seances": [
            {
                "date": "2026-01-01T10:00:00",
                "phases": [{"minutes": 15, "niveau": 12}],
                "type": "complete",
            }
        ],
    }
    isolated_app.DATA_FILE.write_text(json.dumps(v2), encoding="utf-8")
    data, error = isolated_app.load()
    assert error is None
    assert data["version"] == 3
    assert data["weighings"][0]["weight"] == 80
    assert data["sessions"][0]["phases"] == [{"minutes": 15, "level": 12}]
    assert data["sessions"][0]["id"]
    # the backup is tagged "v2", the version it actually came from
    assert list(isolated_app.DATA_DIR.glob("data-v2-*.json"))
    assert not list(isolated_app.DATA_DIR.glob("data-v1-*.json"))


def test_load_leaves_an_already_v3_file_untouched(isolated_app):
    isolated_app.DATA_DIR.mkdir(parents=True)
    v3 = {
        "version": 3,
        "weighings": [{"id": "abc123", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [],
    }
    isolated_app.DATA_FILE.write_text(json.dumps(v3), encoding="utf-8")
    data, error = isolated_app.load()
    assert error is None
    assert data["weighings"][0]["weight"] == 80
    assert data["weighings"][0]["id"] == "abc123"
    # no backup should have been made: there was nothing to migrate
    assert not list(isolated_app.DATA_DIR.glob("data-v1-*.json"))
    assert not list(isolated_app.DATA_DIR.glob("data-v2-*.json"))


def test_write_then_read_session_marker(isolated_app):
    marker_out = {
        "mode": "program",
        "duration": 900,
        "clock_start": "2026-01-01T10:00:00",
        "accumulated": 0.0,
        "paused": False,
        "target_minutes": 15,
        "level": 12,
    }
    isolated_app.write_session_marker(marker_out)
    marker = isolated_app.read_session_marker()
    assert marker == marker_out
    assert stat.S_IMODE(isolated_app.SESSION_FILE.stat().st_mode) == 0o600
    isolated_app.clear_session_marker()
    assert isolated_app.read_session_marker() is None


def test_read_session_marker_without_a_file_returns_none(isolated_app):
    assert isolated_app.read_session_marker() is None


def test_read_session_marker_rejects_a_non_dict_content(isolated_app):
    isolated_app.STATE_DIR.mkdir(parents=True)
    isolated_app.SESSION_FILE.write_text("[1, 2, 3]", encoding="utf-8")
    assert isolated_app.read_session_marker() is None


def test_read_session_marker_translates_the_old_french_keys_once(isolated_app):
    """A marker written before chantier 4c (French keys and mode value): a
    session that happened to be in progress across the upgrade must not be
    dropped."""
    isolated_app.STATE_DIR.mkdir(parents=True)
    isolated_app.SESSION_FILE.write_text(
        json.dumps(
            {
                "mode": "programme",
                "duree": 900,
                "debut_horloge": "2026-01-01T10:00:00",
                "cumul": 0.0,
                "en_pause": False,
                "objectif_minutes": 15,
                "niveau": 12,
            }
        ),
        encoding="utf-8",
    )
    assert isolated_app.read_session_marker() == {
        "mode": "program",
        "duration": 900,
        "clock_start": "2026-01-01T10:00:00",
        "accumulated": 0.0,
        "paused": False,
        "target_minutes": 15,
        "level": 12,
    }


def test_read_session_marker_translates_an_old_mode_value_with_new_keys(isolated_app):
    """A marker written between this chantier's first two branches: English
    keys already, but the mode value not translated yet."""
    isolated_app.STATE_DIR.mkdir(parents=True)
    isolated_app.SESSION_FILE.write_text(
        json.dumps(
            {
                "mode": "douce",
                "duration": 300,
                "clock_start": "2026-01-01T10:00:00",
                "accumulated": 0.0,
                "paused": False,
                "target_minutes": 15,
                "level": 10,
            }
        ),
        encoding="utf-8",
    )
    marker = isolated_app.read_session_marker()
    assert marker["mode"] == "gentle"


def test_read_session_marker_rejects_an_unknown_mode_value_with_old_keys(isolated_app):
    isolated_app.STATE_DIR.mkdir(parents=True)
    isolated_app.SESSION_FILE.write_text(
        json.dumps(
            {
                "mode": "not-a-real-mode",
                "duree": 900,
                "debut_horloge": "2026-01-01T10:00:00",
                "cumul": 0.0,
                "en_pause": False,
                "objectif_minutes": 15,
                "niveau": 12,
            }
        ),
        encoding="utf-8",
    )
    assert isolated_app.read_session_marker() is None


def test_read_session_marker_rejects_an_incomplete_old_marker(isolated_app):
    isolated_app.STATE_DIR.mkdir(parents=True)
    isolated_app.SESSION_FILE.write_text(
        json.dumps({"mode": "program", "duree": 900}), encoding="utf-8"
    )
    assert isolated_app.read_session_marker() is None


def test_read_session_marker_rejects_an_unknown_mode_value(isolated_app):
    isolated_app.STATE_DIR.mkdir(parents=True)
    isolated_app.SESSION_FILE.write_text(
        json.dumps(
            {
                "mode": "not-a-real-mode",
                "duration": 900,
                "clock_start": "2026-01-01T10:00:00",
                "accumulated": 0.0,
                "paused": False,
                "target_minutes": 15,
                "level": 12,
            }
        ),
        encoding="utf-8",
    )
    assert isolated_app.read_session_marker() is None


def test_clear_session_marker_without_a_file_does_nothing(isolated_app):
    isolated_app.clear_session_marker()  # must not raise


def test_migrate_v1_to_v2_falls_back_to_the_default_weight(isolated_app):
    raw = {"poids": "pas un nombre", "seances": []}
    migrated = isolated_app.migrate_v1_to_v2(raw)
    assert migrated["pesees"][0]["poids"] == isolated_app.DEFAULT_WEIGHT


def test_migrate_v1_to_v2_rejects_an_incomplete_session():
    raw = {
        "poids": 80,
        "seances": [{"date": "2026-01-01T10:00:00", "minutes": 15, "type": "complete"}],
    }
    with pytest.raises(ValueError):
        app.migrate_v1_to_v2(raw)


def test_migrate_v2_to_v3_translates_keys_and_assigns_ids():
    raw = {
        "pesees": [{"date": "2026-01-01T00:00:00", "poids": 80}],
        "seances": [
            {
                "date": "2026-01-01T10:00:00",
                "phases": [{"minutes": 15, "niveau": 12}],
                "type": "complete",
            }
        ],
        "rappel_pesee": True,
        "dernier_rappel_pesee": "2026-01-01T00:00:00",
        "rappel_seance": False,
        "dernier_rappel_seance": None,
        "debut_programme": None,
    }
    migrated = app.migrate_v2_to_v3(raw)
    assert migrated["version"] == 3
    assert migrated["weighings"] == [
        {
            "id": migrated["weighings"][0]["id"],
            "date": "2026-01-01T00:00:00",
            "weight": 80,
        }
    ]
    assert migrated["sessions"][0]["phases"] == [{"minutes": 15, "level": 12}]
    assert migrated["sessions"][0]["id"]
    assert migrated["weighing_reminder"] is True
    assert migrated["last_weighing_reminder"] == "2026-01-01T00:00:00"
    assert migrated["session_reminder"] is False
    assert migrated["program_start"] is None


def test_migrate_v2_to_v3_translates_session_type_values():
    raw = {
        "pesees": [],
        "seances": [
            {
                "date": "2026-01-01T10:00:00",
                "phases": [{"minutes": 5, "niveau": 10}],
                "type": "douce",
            },
            {
                "date": "2026-01-02T10:00:00",
                "phases": [{"minutes": 10, "niveau": 12}],
                "type": "courte",
            },
            {
                "date": "2026-01-03T10:00:00",
                "phases": [{"minutes": 20, "niveau": 9}],
                "type": "libre",
            },
            {
                "date": "2026-01-04T10:00:00",
                "phases": [{"minutes": 15, "niveau": 12}],
                "type": "complete",
            },
        ],
    }
    migrated = app.migrate_v2_to_v3(raw)
    assert [s["type"] for s in migrated["sessions"]] == [
        "gentle",
        "short",
        "free",
        "complete",
    ]


def test_migrate_v2_to_v3_rejects_an_unknown_session_type():
    raw = {
        "pesees": [],
        "seances": [
            {
                "date": "2026-01-01T10:00:00",
                "phases": [{"minutes": 5, "niveau": 10}],
                "type": "inconnu",
            }
        ],
    }
    with pytest.raises(ValueError):
        app.migrate_v2_to_v3(raw)


def test_migrate_v2_to_v3_assigns_distinct_ids_even_with_the_same_date():
    same_date = "2026-01-01T10:00:00"
    raw = {
        "pesees": [],
        "seances": [
            {
                "date": same_date,
                "phases": [{"minutes": 10, "niveau": 9}],
                "type": "libre",
            },
            {
                "date": same_date,
                "phases": [{"minutes": 20, "niveau": 9}],
                "type": "libre",
            },
        ],
    }
    migrated = app.migrate_v2_to_v3(raw)
    ids = {s["id"] for s in migrated["sessions"]}
    assert len(ids) == 2


def test_migrate_v2_to_v3_rejects_an_incomplete_session():
    raw = {"pesees": [], "seances": [{"date": "2026-01-01T10:00:00", "type": "libre"}]}
    with pytest.raises(ValueError):
        app.migrate_v2_to_v3(raw)


def test_migrate_v2_to_v3_rejects_weighings_not_a_list():
    with pytest.raises(ValueError):
        app.migrate_v2_to_v3({"pesees": "nope", "seances": []})


def test_migrate_v2_to_v3_rejects_sessions_not_a_list():
    with pytest.raises(ValueError):
        app.migrate_v2_to_v3({"pesees": [], "seances": "nope"})


def test_migrate_v2_to_v3_rejects_an_incomplete_weighing():
    raw = {"pesees": [{"date": "2026-01-01T00:00:00"}], "seances": []}
    with pytest.raises(ValueError):
        app.migrate_v2_to_v3(raw)


def test_migrate_v2_to_v3_rejects_phases_not_a_list():
    raw = {
        "pesees": [],
        "seances": [{"date": "2026-01-01T10:00:00", "phases": "nope", "type": "libre"}],
    }
    with pytest.raises(ValueError):
        app.migrate_v2_to_v3(raw)


def test_migrate_v2_to_v3_rejects_an_incomplete_phase():
    raw = {
        "pesees": [],
        "seances": [
            {
                "date": "2026-01-01T10:00:00",
                "phases": [{"minutes": 10}],
                "type": "libre",
            }
        ],
    }
    with pytest.raises(ValueError):
        app.migrate_v2_to_v3(raw)


def test_validate_and_normalize_backward_compatible_without_new_fields():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [],
    }
    data = app.validate_and_normalize(raw)
    assert data["weighing_reminder"] is False
    assert data["session_reminder"] is False
    assert data["last_weighing_reminder"] is None
    assert data["program_start"] is None


def test_validate_and_normalize_accepts_no_weighing_yet():
    data = app.validate_and_normalize({"weighings": [], "sessions": []})
    assert data["weighings"] == []


def test_validate_and_normalize_rejects_weighings_not_a_list():
    with pytest.raises(ValueError):
        app.validate_and_normalize({"weighings": "nope", "sessions": []})


def test_validate_and_normalize_rejects_non_dict_content():
    with pytest.raises(ValueError):
        app.validate_and_normalize([])


def test_validate_and_normalize_rejects_incomplete_weighing():
    raw = {"weighings": [{"id": "a", "date": "2026-01-01T00:00:00"}], "sessions": []}
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_a_missing_weighing_id():
    raw = {
        "weighings": [{"date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_an_empty_weighing_id():
    raw = {
        "weighings": [{"id": "", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_incomplete_phase():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [
            {
                "id": "s1",
                "date": "2026-01-01T10:00:00",
                "type": "free",
                "phases": [{"minutes": 10}],
            }
        ],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_sessions_not_a_list():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": "nope",
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_a_non_dict_session():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": ["nope"],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_an_incomplete_session():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [{"date": "2026-01-01T10:00:00", "type": "free"}],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_a_missing_session_id():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [
            {
                "date": "2026-01-01T10:00:00",
                "type": "free",
                "phases": [{"minutes": 10, "level": 9}],
            }
        ],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_empty_phases():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [
            {"id": "s1", "date": "2026-01-01T10:00:00", "type": "free", "phases": []}
        ],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_an_empty_session_type():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [
            {
                "id": "s1",
                "date": "2026-01-01T10:00:00",
                "type": "",
                "phases": [{"minutes": 10, "level": 9}],
            }
        ],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_non_bool_weighing_reminder():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [],
        "weighing_reminder": "oui",
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_non_bool_session_reminder():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [],
        "session_reminder": "oui",
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_parses_an_existing_reminder_date():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [],
        "last_weighing_reminder": "2026-01-01T00:00:00",
    }
    data = app.validate_and_normalize(raw)
    assert data["last_weighing_reminder"] == "2026-01-01T00:00:00"


def test_save_or_try_save_handles_oserror(isolated_app, monkeypatch, tmp_path):
    # A parent that is a file (not a directory) makes mkdir fail -> OSError
    isolated_app.DATA_DIR = tmp_path / "pas-un-dossier"
    (tmp_path / "pas-un-dossier").write_text("x", encoding="utf-8")
    isolated_app.DATA_FILE = isolated_app.DATA_DIR / "data.json"
    error = isolated_app.try_save(isolated_app.empty_data())
    assert error is not None


def test_validate_and_normalize_rejects_negative_minutes():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [
            {
                "id": "s1",
                "date": "2026-01-01T10:00:00",
                "type": "free",
                "phases": [{"minutes": -5, "level": 9}],
            }
        ],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_level_out_of_bounds():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [
            {
                "id": "s1",
                "date": "2026-01-01T10:00:00",
                "type": "free",
                "phases": [{"minutes": 10, "level": 9999}],
            }
        ],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_a_bool_minutes():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [
            {
                "id": "s1",
                "date": "2026-01-01T10:00:00",
                "type": "free",
                "phases": [{"minutes": True, "level": 9}],
            }
        ],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_rejects_a_fractional_minutes():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [
            {
                "id": "s1",
                "date": "2026-01-01T10:00:00",
                "type": "free",
                "phases": [{"minutes": 10.5, "level": 9}],
            }
        ],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_validate_and_normalize_accepts_a_whole_number_minutes_as_a_float():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [
            {
                "id": "s1",
                "date": "2026-01-01T10:00:00",
                "type": "free",
                "phases": [{"minutes": 10.0, "level": 9}],
            }
        ],
    }
    data = app.validate_and_normalize(raw)
    minutes = data["sessions"][0]["phases"][0]["minutes"]
    assert minutes == 10
    assert type(minutes) is int


def test_validate_and_normalize_rejects_a_non_string_session_date():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 80}],
        "sessions": [
            {
                "id": "s1",
                "date": 20260101,
                "type": "free",
                "phases": [{"minutes": 10, "level": 9}],
            }
        ],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_backup_data_file_returns_none_without_a_current_file(isolated_app):
    assert isolated_app.backup_data_file("before-import") is None


def test_backup_data_file_copies_with_restricted_permissions(isolated_app):
    isolated_app.load()
    copy = isolated_app.backup_data_file("before-import")
    assert copy is not None
    assert copy.name.startswith("data-before-import-")
    assert stat.S_IMODE(copy.stat().st_mode) == 0o600
    assert json.loads(copy.read_text(encoding="utf-8")) == json.loads(
        isolated_app.DATA_FILE.read_text(encoding="utf-8")
    )


def test_export_then_import_round_trips(isolated_app, tmp_path):
    data, _ = isolated_app.load()
    export_path = tmp_path / "export.json"
    isolated_app.export_to(export_path, data)
    assert stat.S_IMODE(export_path.stat().st_mode) == 0o600
    imported = isolated_app.import_from(export_path)
    assert imported["weighings"] == data["weighings"]


def test_import_from_rejects_invalid_content(isolated_app, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("null", encoding="utf-8")
    with pytest.raises(ValueError):
        isolated_app.import_from(bad)


def test_import_from_migrates_a_v1_export(isolated_app, tmp_path):
    v1_export = tmp_path / "v1.json"
    v1_export.write_text(
        json.dumps(
            {
                "version": 1,
                "poids": 80,
                "seances": [
                    {
                        "date": "2026-01-01T10:00:00",
                        "minutes": 15,
                        "niveau": 12,
                        "type": "complete",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    imported = isolated_app.import_from(v1_export)
    assert imported["version"] == 3
    assert imported["weighings"][0]["weight"] == 80


def test_import_from_migrates_a_v2_export(isolated_app, tmp_path):
    v2_export = tmp_path / "v2.json"
    v2_export.write_text(
        json.dumps(
            {
                "version": 2,
                "pesees": [{"date": "2026-01-01T00:00:00", "poids": 80}],
                "seances": [],
            }
        ),
        encoding="utf-8",
    )
    imported = isolated_app.import_from(v2_export)
    assert imported["version"] == 3
    assert imported["weighings"][0]["weight"] == 80


def test_validate_and_normalize_rejects_non_positive_weight():
    raw = {
        "weighings": [{"id": "a", "date": "2026-01-01T00:00:00", "weight": 0}],
        "sessions": [],
    }
    with pytest.raises(ValueError):
        app.validate_and_normalize(raw)


def test_empty_data_has_no_fake_weighing():
    assert app.empty_data()["weighings"] == []


def test_save_fsyncs_the_file_and_the_directory(isolated_app, monkeypatch):
    calls = []
    original_fsync = isolated_app.os.fsync
    monkeypatch.setattr(
        isolated_app.os, "fsync", lambda fd: (calls.append(fd), original_fsync(fd))[1]
    )
    isolated_app.save(isolated_app.empty_data())
    assert len(calls) >= 2, "must fsync both the file and its directory"


def test_write_session_marker_fsyncs_the_file_and_the_directory(
    isolated_app, monkeypatch
):
    calls = []
    original_fsync = isolated_app.os.fsync
    monkeypatch.setattr(
        isolated_app.os, "fsync", lambda fd: (calls.append(fd), original_fsync(fd))[1]
    )
    isolated_app.write_session_marker(
        {
            "mode": "program",
            "duration": 900,
            "clock_start": "2026-01-01T10:00:00",
            "accumulated": 0.0,
            "paused": False,
            "target_minutes": 15,
            "level": 12,
        }
    )
    assert len(calls) >= 2, "must fsync both the file and its directory"


def test_load_rejects_a_future_version(isolated_app):
    isolated_app.DATA_DIR.mkdir(parents=True)
    future = {"version": 99, "weighings": [], "sessions": []}
    isolated_app.DATA_FILE.write_text(json.dumps(future), encoding="utf-8")
    data, error = isolated_app.load()
    assert error is not None
    assert data["version"] == isolated_app.CURRENT_VERSION
    assert list(isolated_app.DATA_DIR.glob("data-illisible-*.json"))


def test_load_broken_json_preserves_the_original_if_the_backup_fails(
    isolated_app, monkeypatch
):
    isolated_app.DATA_DIR.mkdir(parents=True)
    original_bytes = b"{ceci n'est pas du json"
    isolated_app.DATA_FILE.write_bytes(original_bytes)

    def failing_write_bytes(self, data):
        raise OSError("disque plein (simulé)")

    monkeypatch.setattr(isolated_app.Path, "write_bytes", failing_write_bytes)
    _data, error = isolated_app.load()
    assert error is not None
    assert not list(isolated_app.DATA_DIR.glob("data-illisible-*.json"))
    # the original must still be there, untouched: no fresh empty data
    # written over a file we failed to back up
    assert isolated_app.DATA_FILE.read_bytes() == original_bytes
