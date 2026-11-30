# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Application lifecycle: the Bougeotte class (window, CSS, actions,
system integration) and its entry point, main(). Page-specific behaviour
lives in session_page.py/progress_page.py/dialogs.py; Bougeotte combines
them as mixins so they still share one instance's state (self.data,
self.win...), while staying readable as separate files.
"""

from __future__ import annotations

import html
import sys
from datetime import date
from gettext import gettext as _
from typing import Any

from ..core.calculations import todays_session
from ..core.data import (
    LOG,
    AppData,
    clear_session_marker,
    configure_logging,
    is_first_launch,
    load,
    try_save,
)
from ..core.timer import Timer, day_changed
from ._gi import Adw, Gdk, Gio, GLib, Gtk, ProgressPage, SessionPage, Window
from .constants import APP_ID
from .dialogs import DialogsMixin
from .progress_page import ProgressPageMixin
from .session_page import SessionPageMixin

CSS = """
.padded-card { padding: 20px 16px; }
.timer { font-size: 64px; font-weight: 800; font-feature-settings: "tnum"; }
.cell {
  min-width: 52px; min-height: 40px; border-radius: 10px;
  background-color: alpha(currentColor, 0.08);
  font-weight: 800; font-size: 18px;
}
.cell.done { background-color: @success_bg_color; color: @success_fg_color; }
.cell.current {
  background-color: alpha(@accent_bg_color, 0.2); color: @accent_color;
  box-shadow: inset 0 0 0 2px @accent_bg_color;
}
.stat { padding: 12px 4px; }
.stat-value { font-size: 24px; font-weight: 800; }
.badge { padding: 10px 6px; }
.badge-emoji { font-size: 32px; }
.locked { opacity: 0.35; }
"""


class Bougeotte(SessionPageMixin, ProgressPageMixin, DialogsMixin):
    def __init__(self) -> None:
        flags = getattr(
            Gio.ApplicationFlags, "DEFAULT_FLAGS", Gio.ApplicationFlags.FLAGS_NONE
        )
        self.app = Adw.Application(application_id=APP_ID, flags=flags)
        self.app.connect("activate", self.on_activate)
        self.data: AppData
        self.error: str | None
        # Read before load(), which always leaves a data file behind: a
        # second call right after would always report False, regardless
        # of what was actually on disk when the app started.
        self.first_launch = is_first_launch()
        self.data, self.error = load()
        # Any, not Window | None: built in on_activate (not before, that's
        # the normal lifecycle of a Gio.Application), so never None once
        # the methods below get called. gi has no stubs, so a more precise
        # type would not be something mypy could actually check anyway.
        self.win: Any = None
        self.session_page: Any = None
        self.progress_page: Any = None
        self.session_store: Any = None
        self.weighing_store: Any = None
        self.objective = todays_session(
            self.data["sessions"], self.data.get("program_start")
        )
        self.timer: Timer | None = None
        self.tick_id = 0
        self.last_marker_minute = 0
        self.inhibit_cookie = 0
        self.displayed_day = date.today()

    def run(self, argv: list[str]) -> int:
        return int(self.app.run(argv))

    # -- setup ------------------------------------------------------------

    def on_activate(self, app: Any) -> None:
        if self.win:
            self.win.present()
            return
        self.load_css()
        self.win = Window(application=app)
        self.session_page = SessionPage()
        self.progress_page = ProgressPage()
        self.win.view_stack.add_titled_with_icon(
            self.session_page,
            "session",
            _("Today"),
            "media-playback-start-symbolic",
        )
        self.win.view_stack.add_titled_with_icon(
            self.progress_page, "progress", _("Progress"), "starred-symbolic"
        )

        self.wire_session_page()
        self.wire_progress_page()
        self.setup_actions()

        self.win.connect("close-request", self.on_close_request)
        self.refresh_session_page()
        self.refresh_progress_page()
        self.win.present()
        if self.error:
            self.progress_page.data_file_banner.set_title(self.error)
            self.progress_page.data_file_banner.set_revealed(True)
        elif self.first_launch:
            # A corrupt file (self.error, above) still means there was
            # one; only a truly empty sandbox gets the import prompt.
            self.show_import_banner()
            self.win.view_stack.set_visible_child_name("progress")
        self.check_resumable_session()
        self.check_weighing_reminder()
        self.check_session_reminder()
        GLib.timeout_add_seconds(60, self.check_day_changed)

    def setup_actions(self) -> None:
        """Keyboard shortcuts (start, pause, finish, quit) and the "About"
        entry of the primary menu: Gio.SimpleAction so the accelerators work
        from anywhere in the window, not just while a button has focus."""
        actions = [
            ("start-session", self.action_start_session, ["<primary>Return"]),
            ("toggle-pause", self.action_toggle_pause, ["<primary>p"]),
            ("finish-session", self.action_finish_session, ["<primary>End"]),
            ("quit", self.action_quit, ["<primary>q"]),
        ]
        for name, callback, accels in actions:
            simple_action = Gio.SimpleAction.new(name, None)
            simple_action.connect("activate", callback)
            self.app.add_action(simple_action)
            self.app.set_accels_for_action(f"app.{name}", accels)
        about_action = Gio.SimpleAction.new("about", None)
        about_action.connect("activate", self.show_about_dialog)
        self.app.add_action(about_action)

    def action_start_session(self, _action: Any, _param: Any) -> None:
        self.start_session(mode="program")

    def action_toggle_pause(self, _action: Any, _param: Any) -> None:
        self.toggle_pause()

    def action_finish_session(self, _action: Any, _param: Any) -> None:
        self.finish_session()

    def action_quit(self, _action: Any, _param: Any) -> None:
        self.app.quit()

    def check_day_changed(self) -> bool:
        """If the app stays open past midnight, refreshes the screen on its
        own."""
        today = date.today()
        if day_changed(today, self.displayed_day):
            self.displayed_day = today
            if self.timer is None:
                self.refresh_session_page()
            self.refresh_progress_page()
        return True

    def load_css(self) -> None:
        css = Gtk.CssProvider()
        if hasattr(css, "load_from_string"):
            css.load_from_string(CSS)
        else:
            css.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def show_toast(
        self, text: str, button: str | None = None, callback: Any = None
    ) -> None:
        t = Adw.Toast.new(html.escape(text, quote=False))
        t.set_timeout(4)
        if button:
            t.set_button_label(button)
            t.connect("button-clicked", callback)
        self.win.toast_overlay.add_toast(t)

    def save_or_warn(self) -> bool:
        """Saves the data; warns with a toast on failure, without losing
        anything in memory."""
        error = try_save(self.data)
        if error:
            self.show_toast(
                _(
                    "Could not save (disk space or permissions?). Nothing is "
                    "lost for now, but try again soon."
                )
            )
        return error is None

    # -- system -----------------------------------------------------------

    def inhibit_suspend(self) -> None:
        if self.inhibit_cookie:
            return
        try:
            flags = (
                Gtk.ApplicationInhibitFlags.SUSPEND | Gtk.ApplicationInhibitFlags.IDLE
            )
            self.inhibit_cookie = self.app.inhibit(
                self.win, flags, _("Session in progress")
            )
        except Exception as exc:
            LOG.warning("Failed to inhibit suspend: %s", exc)
            self.inhibit_cookie = 0

    def uninhibit_suspend(self) -> None:
        if not self.inhibit_cookie:
            return
        try:
            self.app.uninhibit(self.inhibit_cookie)
        except Exception as exc:
            LOG.warning("Failed to inhibit suspend: %s", exc)
        finally:
            self.inhibit_cookie = 0

    def play_end_sound(self) -> None:
        # Gtk.MediaFile depends on GStreamer, which can crash instead of
        # failing cleanly (observed on NixOS): stick to the system beep,
        # and the sound of the notification sent right after (see
        # docs/internal/REVUE_CODE.md, bug 7).
        display = Gdk.Display.get_default()
        if display:
            try:
                display.beep()
            except Exception as exc:
                LOG.warning("End-of-session beep failed: %s", exc)

    def notify(self, title: str, body: str) -> None:
        try:
            n = Gio.Notification.new(title)
            n.set_body(body)
            self.app.send_notification("session-finished", n)
        except Exception as exc:
            LOG.warning("Failed to send the notification: %s", exc)

    def on_close_request(self, *_args: Any) -> bool:
        # Closing the window during a session records it instead of losing
        # it. Under a minute, the session is abandoned: the marker is
        # cleared right away, to never leave a ghost session to re-offer on
        # the next launch (see docs/internal/ROADMAP.md, chantier 2b).
        if self.timer is not None:
            if self.timer.elapsed() >= 60:
                self.finish_session()
            else:
                clear_session_marker()
        return False


def main() -> int:
    configure_logging()
    if Adw is None:
        print(
            _(
                "GTK4 or libadwaita not found.\n"
                "Fedora: sudo dnf install python3-gobject gtk4 libadwaita\n"
                "Ubuntu/Mint: sudo apt install python3-gi gir1.2-gtk-4.0 "
                "gir1.2-adw-1\n"
                "Arch: sudo pacman -S python-gobject gtk4 libadwaita\n"
                "NixOS: see README.md"
            ),
            file=sys.stderr,
        )
        return 1
    if (Adw.MAJOR_VERSION, Adw.MINOR_VERSION) < (1, 4):
        version = f"{Adw.MAJOR_VERSION}.{Adw.MINOR_VERSION}.{Adw.MICRO_VERSION}"
        print(
            _(
                "libadwaita {version} found, but Bougeotte needs at least "
                "1.4 (Adw.ToolbarView and Adw.SpinRow date from that "
                "version).\nUpdate your distribution, or see README.md."
            ).format(version=version),
            file=sys.stderr,
        )
        return 1
    return Bougeotte().run(sys.argv)
