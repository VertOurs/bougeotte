# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Dialogs: the "About" window, the resumable/stale-session prompts shown
at startup, and the small forms to edit or add a session or a weighing.
"""

from __future__ import annotations

from datetime import datetime
from gettext import gettext as _
from typing import Any

from ..core.calculations import (
    GENTLE_LEVEL,
    GENTLE_MINUTES,
    format_date,
    is_future_date,
)
from ..core.data import (
    LEVEL_MAX,
    LEVEL_MIN,
    SessionDict,
    SessionMarker,
    clear_session_marker,
    generate_id,
    read_session_marker,
)
from ..core.timer import (
    FinishedSession,
    classify_stale_marker,
    is_marker_stale,
    marker_start,
)
from ._gi import Adw, Gtk
from ._protocol import BougeotteProtocol
from .constants import APP_ID, APP_VERSION


class DialogsMixin:
    """One of the mixins Bougeotte (app.py) combines; see _protocol.py for
    what it expects from the rest of the class."""

    def show_about_dialog(self: BougeotteProtocol, _action: Any, _param: Any) -> None:
        about = Adw.AboutDialog(
            application_name="Bougeotte",
            application_icon=APP_ID,
            version=APP_VERSION,
            developer_name="VertOurs",
            license_type=Gtk.License.GPL_3_0,
            website="https://github.com/VertOurs/bougeotte",
            comments=_("Playful tracking of a desk elliptical bike."),
        )
        about.present(self.win)

    # -- resumable / stale session, at startup -----------------------------

    def check_resumable_session(self: BougeotteProtocol) -> None:
        marker = read_session_marker()
        if marker is None:
            return
        if is_marker_stale(marker, datetime.now()):
            # The timer would have rung on its own while the app was closed,
            # but the time elapsed since the marker's last write says
            # nothing about how much was actually pedaled (the app may have
            # stayed closed well past the end without ever reopening): offer
            # to record it instead of recording it outright (see
            # docs/internal/ROADMAP.md, chantier 2b).
            self.offer_stale_session(marker)
        else:
            self.offer_resume_session(marker)

    def offer_stale_session(self: BougeotteProtocol, marker: SessionMarker) -> None:
        """The marker is only cleared once the dialog gets an explicit
        answer: closing the window without choosing leaves it in place, so
        the same question comes back at the next launch instead of silently
        losing the session (see docs/internal/ROADMAP.md, chantier 4c)."""
        result = classify_stale_marker(marker)
        if result is None:
            clear_session_marker()
            return
        when = marker_start(marker)
        dialog = Adw.AlertDialog(
            heading=_("Unrecorded session?"),
            body=_(
                "{minutes} min of pedaling seems to have happened on "
                "{date} without being recorded."
            ).format(minutes=result.minutes, date=format_date(when.date())),
        )
        dialog.add_response("ignore", _("Ignore"))
        dialog.add_response("add", _("Add"))
        dialog.set_response_appearance("add", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("add")
        dialog.connect("response", self._on_stale_session_response, result, when)
        dialog.present(self.win)

    def _on_stale_session_response(
        self: BougeotteProtocol,
        _dialog: Any,
        response: str,
        result: FinishedSession,
        when: datetime,
    ) -> None:
        if response not in ("add", "ignore"):
            return
        clear_session_marker()
        if response == "add":
            self.record_session(result.phases, result.session_type, when)

    def offer_resume_session(self: BougeotteProtocol, marker: SessionMarker) -> None:
        """Same treatment as offer_stale_session(): no answer, no change,
        so the prompt returns next launch instead of the session being
        silently discarded."""
        dialog = Adw.AlertDialog(
            heading=_("Resume the session?"),
            body=_("A session was running before closing."),
        )
        dialog.add_response("discard", _("Discard"))
        dialog.add_response("resume", _("Resume"))
        dialog.set_response_appearance("resume", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("resume")
        dialog.connect("response", self._on_resume_session_response, marker)
        dialog.present(self.win)

    def _on_resume_session_response(
        self: BougeotteProtocol, _dialog: Any, response: str, marker: SessionMarker
    ) -> None:
        if response == "resume":
            self.resume_session(marker)
        elif response == "discard":
            clear_session_marker()

    # -- session / weighing forms -------------------------------------------

    def open_edit_session(
        self: BougeotteProtocol,
        _button: Any,
        session_id: str,
        current_minutes: int,
        current_level: int,
    ) -> None:
        """Flattens the session to a single phase (a deliberate
        simplification: this is not a replay of the session, just an
        after-the-fact correction of duration/level; a level change made
        mid-session is not preserved)."""
        dialog = Adw.Dialog(title=_("Edit session"), content_width=360)
        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            margin_top=10,
            margin_bottom=10,
            margin_start=10,
            margin_end=10,
        )
        minutes_row = Adw.SpinRow.new_with_range(1, 180, 1)
        minutes_row.set_title(_("Duration (minutes)"))
        minutes_row.set_value(current_minutes)
        level_row = Adw.SpinRow.new_with_range(LEVEL_MIN, LEVEL_MAX, 1)
        level_row.set_title(_("Level"))
        level_row.set_value(current_level)
        ok_button = Gtk.Button(label=_("Save"), halign=Gtk.Align.END)
        ok_button.add_css_class("suggested-action")

        def validate(_b: Any) -> None:
            for s in self.data["sessions"]:
                if s["id"] == session_id:
                    s["phases"] = [
                        {
                            "minutes": int(minutes_row.get_value()),
                            "level": int(level_row.get_value()),
                        }
                    ]
                    break
            self.save_or_warn()
            dialog.close()
            self.rebuild_session_store()
            self.refresh_session_page()
            self.refresh_dynamic_blocks()

        ok_button.connect("clicked", validate)
        box.append(minutes_row)
        box.append(level_row)
        box.append(ok_button)
        dialog.set_child(box)
        dialog.present(self.win)

    def open_add_session(self: BougeotteProtocol, _button: Any) -> None:
        """Adds a past session, always as free pedaling (never skews the
        program grid, see docs/internal/REVUE_CODE.md, bug 8)."""
        dialog = Adw.Dialog(title=_("Add a past session"), content_width=360)
        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            margin_top=10,
            margin_bottom=10,
            margin_start=10,
            margin_end=10,
        )
        calendar = Gtk.Calendar()
        minutes_row = Adw.SpinRow.new_with_range(1, 180, 1)
        minutes_row.set_title(_("Duration (minutes)"))
        minutes_row.set_value(GENTLE_MINUTES)
        level_row = Adw.SpinRow.new_with_range(LEVEL_MIN, LEVEL_MAX, 1)
        level_row.set_title(_("Level"))
        level_row.set_value(GENTLE_LEVEL)
        ok_button = Gtk.Button(label=_("Add"), halign=Gtk.Align.END)
        ok_button.add_css_class("suggested-action")

        def validate(_b: Any) -> None:
            day = calendar.get_date()
            d = datetime(
                day.get_year(), day.get_month(), day.get_day_of_month(), 12, 0, 0
            )
            if is_future_date(d.date()):
                self.show_toast(_("Cannot add a session in the future."))
                return
            s: SessionDict = {
                "id": generate_id(),
                "date": d.isoformat(),
                "phases": [
                    {
                        "minutes": int(minutes_row.get_value()),
                        "level": int(level_row.get_value()),
                    }
                ],
                "type": "free",
            }
            self.data["sessions"].append(s)
            self.data["sessions"].sort(key=lambda s: s["date"])
            self.save_or_warn()
            dialog.close()
            self.rebuild_session_store()
            self.refresh_session_page()
            self.refresh_dynamic_blocks()

        ok_button.connect("clicked", validate)
        box.append(calendar)
        box.append(minutes_row)
        box.append(level_row)
        box.append(ok_button)
        dialog.set_child(box)
        dialog.present(self.win)

    def open_edit_weighing(
        self: BougeotteProtocol, _button: Any, weighing_id: str, current_weight_: int
    ) -> None:
        dialog = Adw.Dialog(title=_("Edit weighing"), content_width=360)
        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            margin_top=10,
            margin_bottom=10,
            margin_start=10,
            margin_end=10,
        )
        row = Adw.SpinRow.new_with_range(40, 250, 1)
        row.set_title(_("New weight (kg)"))
        row.set_value(current_weight_)
        ok_button = Gtk.Button(label=_("Save"), halign=Gtk.Align.END)
        ok_button.add_css_class("suggested-action")

        def validate(_b: Any) -> None:
            for w in self.data["weighings"]:
                if w["id"] == weighing_id:
                    w["weight"] = int(row.get_value())
                    break
            self.save_or_warn()
            dialog.close()
            self.rebuild_weighing_store()
            self.rebuild_session_store()
            self.refresh_current_weight()
            self.refresh_dynamic_blocks()

        ok_button.connect("clicked", validate)
        box.append(row)
        box.append(ok_button)
        dialog.set_child(box)
        dialog.present(self.win)
