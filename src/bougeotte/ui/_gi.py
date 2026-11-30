# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""The one place that imports PyGObject (`gi`): every name below falls back
to None if it is not installed, so the rest of `ui/` can import freely
without each module repeating the same try/except. `main()` (see app.py)
checks `Adw is None` and prints a clear message instead of ever
instantiating anything that would need it.
"""

from __future__ import annotations

# Imported before the gi try/except below, on purpose: core.data binds the
# gettext domain as an import side effect (see its own comment), and
# building a Gtk.Template from a .ui file with translatable="yes"
# properties calls gettext right when the XML is parsed. That parsing
# happens at class-definition time in templates.py, imported inside the
# try block right after this, so the domain must already be bound by now.
from ..core.data import SessionDict, WeighingDict

try:
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import (
        Adw,
        Gdk,
        Gio,
        GLib,
        GObject,
        Gtk,
    )

    # Imported here, not at module level: building a Gtk.Template fails
    # immediately if gi is missing, so this has to stay inside the same
    # net as the gi import itself.
    from .templates import ProgressPage, SessionPage, SessionRow, WeighingRow, Window

    class SessionItem(GObject.Object):  # type: ignore[misc]
        """Wraps one session dict for Gio.ListStore (a plain dict cannot be a
        store item: GObject identity is what lets the store tell rows apart)."""

        def __init__(self, session: SessionDict) -> None:
            super().__init__()
            self.session = session

    class WeighingItem(GObject.Object):  # type: ignore[misc]
        """Wraps one weighing dict for Gio.ListStore, for the same reason."""

        def __init__(self, weighing: WeighingDict) -> None:
            super().__init__()
            self.weighing = weighing
except (ImportError, ValueError):
    Adw = Gdk = Gio = GLib = GObject = Gtk = None
    ProgressPage = SessionPage = SessionRow = WeighingRow = Window = None  # type: ignore[assignment,misc]
    SessionItem = WeighingItem = None  # type: ignore[assignment,misc]

__all__ = [
    "Adw",
    "GLib",
    "GObject",
    "Gdk",
    "Gio",
    "Gtk",
    "ProgressPage",
    "SessionItem",
    "SessionPage",
    "SessionRow",
    "WeighingItem",
    "WeighingRow",
    "Window",
]
