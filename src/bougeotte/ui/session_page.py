# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Today's-session page: the timer (start, pause, finish, resume after an
unplanned shutdown), manual entry, and recording a finished session.
"""

from __future__ import annotations

import random
from datetime import datetime
from gettext import gettext as _
from typing import Any

from ..core.calculations import (
    GENTLE_LEVEL,
    GENTLE_MINUTES,
    HALFWAY,
    current_weight,
    format_time,
    kcal,
    message_of_the_day,
    todays_session,
)
from ..core.calculations import record_session as compute_recorded_session
from ..core.data import (
    Mode,
    PhaseDict,
    SessionMarker,
    clear_session_marker,
    write_session_marker,
)
from ..core.timer import Timer, build_marker, resume_timer, start_timer
from ._gi import GLib
from ._protocol import BougeotteProtocol


class SessionPageMixin:
    """One of the mixins Bougeotte (app.py) combines; see _protocol.py for
    what it expects from the rest of the class."""

    # Declared here, not just assigned in start_session()/finish_session():
    # without this, mypy infers this attribute's type from whichever
    # self.timer = ... assignment it meets first while scanning this
    # mixin's own methods (always Timer, never None, since that happens to
    # be start_session()'s), ignoring the `self: BougeotteProtocol`
    # annotation those methods actually use, and conflicts with the
    # `Timer | None` Bougeotte.__init__ (app.py) assigns.
    timer: Timer | None

    def wire_session_page(self: BougeotteProtocol) -> None:
        p = self.session_page
        p.minutes_row.connect("notify::value", self.on_minutes_changed)
        p.level_row.connect("notify::value", self.on_level_changed)
        p.start_button.connect("clicked", lambda *_: self.start_session(mode="program"))
        p.pause_button.connect("clicked", self.toggle_pause)
        p.finish_button.connect("clicked", lambda *_: self.finish_session())
        p.gentle_button.connect("clicked", lambda *_: self.start_session(mode="gentle"))
        p.free_button.connect("clicked", lambda *_: self.start_session(mode="free"))
        p.manual_button.connect("clicked", self.manual_entry)

    def refresh_session_page(self: BougeotteProtocol) -> None:
        sessions = self.data["sessions"]
        self.objective = todays_session(sessions, self.data.get("program_start"))
        self.session_page.status_label.set_label(message_of_the_day(sessions))
        if self.timer is not None:
            return
        o = self.objective
        p = self.session_page
        p.title_label.set_label(o.title)
        p.instruction_label.set_label(
            _("{minutes} minutes at level {level}").format(
                minutes=o.minutes, level=o.level
            )
        )
        p.note_label.set_label(o.note)
        p.note_label.set_visible(bool(o.note))
        p.minutes_row.set_value(o.minutes)
        p.level_row.set_value(o.level)
        self.display_time(o.minutes * 60)
        p.progress_bar.set_fraction(0)
        cal = kcal(o.minutes, o.level, current_weight(self.data))
        p.kcal_label.set_label(_("≈ {kcal} kcal planned").format(kcal=cal))
        self.update_buttons()

    def update_buttons(self: BougeotteProtocol) -> None:
        p = self.session_page
        p.start_button.set_visible(self.timer is None)
        p.running_row.set_visible(self.timer is not None)
        paused = self.timer is not None and self.timer.paused
        p.pause_button.set_label(_("▶  Resume") if paused else _("⏸  Pause"))
        for w in (p.minutes_row, p.gentle_button, p.free_button, p.manual_button):
            w.set_sensitive(self.timer is None)

    def display_time(self: BougeotteProtocol, seconds: float) -> None:
        self.session_page.timer_label.set_label(format_time(seconds))

    def on_minutes_changed(self: BougeotteProtocol, row: Any, _pspec: Any) -> None:
        if self.timer is None:
            minutes = int(row.get_value())
            self.display_time(minutes * 60)
            level = int(self.session_page.level_row.get_value())
            cal = kcal(minutes, level, current_weight(self.data))
            self.session_page.kcal_label.set_label(
                _("≈ {kcal} kcal planned").format(kcal=cal)
            )

    def on_level_changed(self: BougeotteProtocol, row: Any, _pspec: Any) -> None:
        """Automatic phase tracking: a level change mid-session closes the
        current phase and opens a new one (see core.timer.Timer)."""
        if self.timer is None:
            return
        self.timer.change_level(int(row.get_value()))

    # -- timer --------------------------------------------------------------

    def start_session(self: BougeotteProtocol, mode: Mode = "program") -> None:
        if self.timer is not None:
            return
        p = self.session_page
        level = int(p.level_row.get_value())
        if mode == "gentle":
            duration = GENTLE_MINUTES * 60
            p.level_row.set_value(GENTLE_LEVEL)
            level = GENTLE_LEVEL
            p.title_label.set_label(_("Gentle session"))
            p.instruction_label.set_label(
                _("{minutes} minutes at level {level}").format(
                    minutes=GENTLE_MINUTES, level=GENTLE_LEVEL
                )
            )
            p.note_label.set_visible(False)
        elif mode == "free":
            duration = int(p.minutes_row.get_value()) * 60
            p.title_label.set_label(_("Free pedaling"))
            minutes = int(p.minutes_row.get_value())
            p.instruction_label.set_label(
                _("{minutes} minutes at level {level}").format(
                    minutes=minutes, level=level
                )
            )
            p.note_label.set_visible(False)
        else:
            duration = int(p.minutes_row.get_value()) * 60
        self.timer = start_timer(
            duration=duration,
            mode=mode,
            target_minutes=self.objective.minutes,
            level=level,
        )
        p.encouragement_label.set_label(
            _("Here we go! You should be able to talk while pedaling.")
        )
        self.inhibit_suspend()
        self.update_buttons()
        self.last_marker_minute = 0
        self.persist_session_marker()
        self.tick_id = GLib.timeout_add(250, self.tick)
        self.tick()

    def resume_session(self: BougeotteProtocol, marker: SessionMarker) -> None:
        if self.timer is not None:
            return
        self.timer = resume_timer(marker)
        self.session_page.level_row.set_value(marker["level"])
        self.session_page.title_label.set_label(_("Session resumed"))
        self.session_page.encouragement_label.set_label(
            _("Session resumed after an unplanned shutdown.")
        )
        self.inhibit_suspend()
        self.update_buttons()
        self.last_marker_minute = int(self.timer.elapsed() // 60)
        self.persist_session_marker()
        self.tick_id = GLib.timeout_add(250, self.tick)
        self.tick()

    def persist_session_marker(self: BougeotteProtocol) -> None:
        if self.timer is None:
            return
        write_session_marker(build_marker(self.timer))

    def tick(self: BougeotteProtocol) -> bool:
        if self.timer is None:
            self.tick_id = 0
            return False
        r = self.timer.tick()
        minute = int(r.elapsed // 60)
        if minute != self.last_marker_minute:
            # Keeps the persisted marker's accumulated time close to the
            # truth throughout the session, not just at start/pause/resume:
            # a crash between two of these ticks loses at most this much
            # pedaling (see core.timer.build_marker).
            self.last_marker_minute = minute
            self.persist_session_marker()
        self.display_time(self.timer.duration - r.elapsed)
        self.session_page.progress_bar.set_fraction(
            min(1.0, r.elapsed / self.timer.duration)
        )
        cal = self.timer.in_progress_kcal(current_weight(self.data))
        self.session_page.kcal_label.set_label(_("🔥 {kcal} kcal").format(kcal=cal))
        if r.half_time:
            self.session_page.encouragement_label.set_label(random.choice(HALFWAY))
        if r.last_minute:
            self.session_page.encouragement_label.set_label(
                _("Last minute! You can drop a level if you want.")
            )
        if r.finished:
            self.tick_id = 0
            self.finish_session(automatic=True)
            return False
        return True

    def toggle_pause(self: BougeotteProtocol, *_args: Any) -> None:
        if self.timer is None:
            return
        self.timer.toggle_pause()
        self.session_page.encouragement_label.set_label(
            _("Paused. Take your time.") if self.timer.paused else _("Back at it!")
        )
        self.update_buttons()
        self.persist_session_marker()

    def finish_session(self: BougeotteProtocol, *, automatic: bool = False) -> None:
        if self.timer is None:
            return
        result = self.timer.finish(automatic=automatic)
        if self.tick_id:
            GLib.source_remove(self.tick_id)
            self.tick_id = 0
        self.timer = None
        self.uninhibit_suspend()
        clear_session_marker()
        if result.minutes < 1:
            self.show_toast(_("Session cancelled (under a minute)."))
            self.session_page.encouragement_label.set_label(
                _("You should be able to talk while pedaling.")
            )
            self.refresh_session_page()
            return
        self.record_session(result.phases, result.session_type)
        if automatic:
            self.play_end_sound()
            self.notify(
                _("Session done!"),
                _("Nice. Pedal gently for another minute, then drink some water."),
            )

    def manual_entry(self: BougeotteProtocol, *_args: Any) -> None:
        # Recorded as free pedaling: never advances the program grid, which
        # only moves through the timer (see docs/internal/REVUE_CODE.md,
        # bug 8).
        button = self.session_page.manual_button
        if not button.get_sensitive():
            return  # anti-double-click guard (see docs/internal/REVUE_CODE.md, bug 6)
        minutes = int(self.session_page.minutes_row.get_value())
        level = int(self.session_page.level_row.get_value())
        self.record_session([{"minutes": minutes, "level": level}], "free")
        # record_session() -> refresh_session_page() -> update_buttons()
        # re-enables the button (the timer is absent): disable it again
        # right after, not before.
        button.set_sensitive(False)
        GLib.timeout_add(1500, self._reenable_manual_button)

    def _reenable_manual_button(self: BougeotteProtocol) -> bool:
        self.session_page.manual_button.set_sensitive(True)
        return False

    # -- recording ------------------------------------------------------------

    def record_session(
        self: BougeotteProtocol,
        phases: list[PhaseDict],
        type_: str,
        when: datetime | None = None,
    ) -> None:
        result = compute_recorded_session(self.data, phases, type_, when)
        self.save_or_warn()
        self.rebuild_session_store()
        self.session_page.encouragement_label.set_label(result.message)
        self.show_toast(
            _("{message} (+{kcal} kcal)").format(
                message=result.message, kcal=result.kcal
            ),
            _("Undo"),
            self.undo_last_session,
        )
        self.refresh_session_page()
        self.refresh_dynamic_blocks()
        for badge in result.new_badges:
            self.show_toast(
                _("{emoji}  New badge: {name}").format(
                    emoji=badge.emoji, name=badge.name
                )
            )

    def undo_last_session(self: BougeotteProtocol, *_args: Any) -> None:
        if self.timer is not None or not self.data["sessions"]:
            return
        self.delete_session(None, self.data["sessions"][-1]["id"])
