# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Tests for show_import_banner in bougeotte.ui.progress_page: the
first-launch prompt added for the Flatpak sandbox, where a user who used
Bougeotte before starts with an empty data directory (see
docs/internal/ROADMAP.md, chantier 5). A fake banner records what it was
told, instead of a real Adw.Banner.
"""

from bougeotte.core.data import empty_data, export_to
from bougeotte.ui.progress_page import ProgressPageMixin


class _FakeBanner:
    def __init__(self):
        self.title = None
        self.button_label = None
        self.revealed = False
        self.handler = None

    def set_title(self, text):
        self.title = text

    def set_button_label(self, text):
        self.button_label = text

    def connect(self, signal, handler):
        assert signal == "button-clicked"
        self.handler = handler

    def set_revealed(self, value):
        self.revealed = value


class _StubProgressPage:
    def __init__(self):
        self.data_file_banner = _FakeBanner()


class _StubBougeotte(ProgressPageMixin):
    def __init__(self):
        self.data = empty_data()
        self.progress_page = _StubProgressPage()
        self.import_called = False

    def import_data(self, *args, **kwargs):
        self.import_called = True

    def save_or_warn(self):
        return True

    def refresh_settings(self):
        pass

    def refresh_session_page(self):
        pass

    def refresh_progress_page(self):
        pass

    def show_toast(self, *args, **kwargs):
        pass


def test_show_import_banner_reveals_a_titled_banner_with_an_import_button():
    stub = _StubBougeotte()

    stub.show_import_banner()

    banner = stub.progress_page.data_file_banner
    assert banner.revealed is True
    assert banner.button_label == "Import…"
    assert banner.title


def test_show_import_banner_button_calls_import_data():
    stub = _StubBougeotte()
    stub.show_import_banner()

    stub.progress_page.data_file_banner.handler(None)

    assert stub.import_called is True


def test_import_file_hides_the_first_launch_banner(isolated_app, tmp_path):
    """A successful import from show_import_banner's "No data found"
    prompt must not leave that same claim displayed above the data it
    just imported."""
    export_path = tmp_path / "export.json"
    export_to(export_path, empty_data())
    stub = _StubBougeotte()
    stub.show_import_banner()
    assert stub.progress_page.data_file_banner.revealed is True

    stub.import_file(export_path)

    assert stub.progress_page.data_file_banner.revealed is False
