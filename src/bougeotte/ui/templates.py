# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Composite widgets loaded from the .ui files next to this module.

Each class only declares its template children: all behaviour stays in
Bougeotte (see __init__.py), which reaches into these through the
children it needs. Keeping these classes free of business logic avoids
duplicating the same wiring in two places.
"""

from pathlib import Path
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

_UI_DIR = Path(__file__).parent


@Gtk.Template(filename=str(_UI_DIR / "window.ui"))
class Window(Adw.ApplicationWindow):  # type: ignore[misc]
    __gtype_name__ = "BougeotteWindow"

    toast_overlay: Any = Gtk.Template.Child()
    view_stack: Any = Gtk.Template.Child()


@Gtk.Template(filename=str(_UI_DIR / "session_page.ui"))
class SessionPage(Gtk.ScrolledWindow):  # type: ignore[misc]
    __gtype_name__ = "BougeotteSessionPage"

    status_label: Any = Gtk.Template.Child()
    card: Any = Gtk.Template.Child()
    title_label: Any = Gtk.Template.Child()
    instruction_label: Any = Gtk.Template.Child()
    note_label: Any = Gtk.Template.Child()
    timer_label: Any = Gtk.Template.Child()
    progress_bar: Any = Gtk.Template.Child()
    kcal_label: Any = Gtk.Template.Child()
    encouragement_label: Any = Gtk.Template.Child()
    start_button: Any = Gtk.Template.Child()
    running_row: Any = Gtk.Template.Child()
    pause_button: Any = Gtk.Template.Child()
    finish_button: Any = Gtk.Template.Child()
    minutes_row: Any = Gtk.Template.Child()
    level_row: Any = Gtk.Template.Child()
    gentle_button: Any = Gtk.Template.Child()
    free_button: Any = Gtk.Template.Child()
    manual_button: Any = Gtk.Template.Child()


@Gtk.Template(filename=str(_UI_DIR / "progress_page.ui"))
class ProgressPage(Gtk.ScrolledWindow):  # type: ignore[misc]
    __gtype_name__ = "BougeotteProgressPage"

    data_file_banner: Any = Gtk.Template.Child()
    dynamic_box: Any = Gtk.Template.Child()
    weighing_history_group: Any = Gtk.Template.Child()
    weighing_list: Any = Gtk.Template.Child()
    badges_box: Any = Gtk.Template.Child()
    session_history_group: Any = Gtk.Template.Child()
    add_session_button: Any = Gtk.Template.Child()
    session_list: Any = Gtk.Template.Child()
    weight_row: Any = Gtk.Template.Child()
    weighing_reminder_row: Any = Gtk.Template.Child()
    session_reminder_row: Any = Gtk.Template.Child()
    export_button: Any = Gtk.Template.Child()
    import_button: Any = Gtk.Template.Child()


@Gtk.Template(filename=str(_UI_DIR / "session_row.ui"))
class SessionRow(Adw.ActionRow):  # type: ignore[misc]
    __gtype_name__ = "BougeotteSessionRow"

    emoji_label: Any = Gtk.Template.Child()
    edit_button: Any = Gtk.Template.Child()
    delete_button: Any = Gtk.Template.Child()


@Gtk.Template(filename=str(_UI_DIR / "weighing_row.ui"))
class WeighingRow(Adw.ActionRow):  # type: ignore[misc]
    __gtype_name__ = "BougeotteWeighingRow"

    edit_button: Any = Gtk.Template.Child()
    delete_button: Any = Gtk.Template.Child()


__all__ = ["ProgressPage", "SessionPage", "SessionRow", "WeighingRow", "Window"]
