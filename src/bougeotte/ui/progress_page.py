# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 VertOurs

"""Progress page: settings, export/import, the session and weighing
history (backed by Gio.ListStore), and the dynamic block below them
(stats, program grid, weight chart, badges).
"""

from __future__ import annotations

from datetime import date, datetime
from gettext import gettext as _
from pathlib import Path
from typing import Any

from ..core.calculations import (
    BADGES,
    PROGRAM,
    SESSION_TYPES,
    SESSIONS_PER_WEEK,
    Stats,
    WeightPoint,
    completed_program_count,
    current_badges,
    current_weight,
    format_date,
    format_number,
    record_weighing,
    session_date,
    session_kcal,
    session_levels,
    session_minutes,
    should_remind_session,
    should_remind_weighing,
    stats,
    weight_trend,
)
from ..core.data import (
    LOG,
    SessionDict,
    WeighingDict,
    backup_data_file,
    export_to,
    import_from,
)
from ._gi import Adw, Gio, GLib, Gtk, SessionItem, SessionRow, WeighingItem, WeighingRow
from ._protocol import BougeotteProtocol


def label(text: str = "", classes: tuple[str, ...] = (), **kw: Any) -> Gtk.Label:
    lbl = Gtk.Label(label=text, **kw)
    for c in classes:
        lbl.add_css_class(c)
    return lbl


class ProgressPageMixin:
    """One of the mixins Bougeotte (app.py) combines; see _protocol.py for
    what it expects from the rest of the class."""

    def wire_progress_page(self: BougeotteProtocol) -> None:
        p = self.progress_page
        p.weight_row.set_value(current_weight(self.data))
        self.weight_handler_id = p.weight_row.connect(
            "notify::value", self.on_weight_changed
        )
        p.weighing_reminder_row.set_active(self.data.get("weighing_reminder", False))
        self.weighing_reminder_handler_id = p.weighing_reminder_row.connect(
            "notify::active", self.on_weighing_reminder_changed
        )
        p.session_reminder_row.set_active(self.data.get("session_reminder", False))
        self.session_reminder_handler_id = p.session_reminder_row.connect(
            "notify::active", self.on_session_reminder_changed
        )
        p.export_button.connect("clicked", self.export_data)
        p.import_button.connect("clicked", self.import_data)
        p.add_session_button.connect("clicked", self.open_add_session)

        self.session_store = Gio.ListStore(item_type=SessionItem)
        p.session_list.bind_model(self.session_store, self.create_session_row)
        p.session_list.set_placeholder(Adw.ActionRow(title=_("Nothing yet")))
        self.weighing_store = Gio.ListStore(item_type=WeighingItem)
        p.weighing_list.bind_model(self.weighing_store, self.create_weighing_row)

    # -- settings -----------------------------------------------------------

    def on_weight_changed(self: BougeotteProtocol, row: Any, _pspec: Any) -> None:
        record_weighing(self.data, int(row.get_value()))
        self.save_or_warn()
        self.rebuild_weighing_store()
        # Weight at a session's date feeds its kcal estimate
        # (session_kcal): a changed weighing can make the kcal already
        # shown on any history row stale.
        self.rebuild_session_store()
        self.refresh_dynamic_blocks()

    def on_weighing_reminder_changed(
        self: BougeotteProtocol, row: Any, _pspec: Any
    ) -> None:
        self.data["weighing_reminder"] = row.get_active()
        self.save_or_warn()

    def check_weighing_reminder(self: BougeotteProtocol) -> None:
        if not should_remind_weighing(self.data):
            return
        self.data["last_weighing_reminder"] = (
            datetime.now().replace(microsecond=0).isoformat()
        )
        self.save_or_warn()
        self.show_toast(
            _(
                "📏 It's been a week: a weigh-in, if you want to check in "
                "(no obligation)."
            )
        )

    def on_session_reminder_changed(
        self: BougeotteProtocol, row: Any, _pspec: Any
    ) -> None:
        self.data["session_reminder"] = row.get_active()
        self.save_or_warn()

    def check_session_reminder(self: BougeotteProtocol) -> None:
        if not should_remind_session(self.data):
            return
        self.data["last_session_reminder"] = (
            datetime.now().replace(microsecond=0).isoformat()
        )
        self.save_or_warn()
        self.show_toast(_("🚴 It's been a few days: a session, if you feel like it?"))

    def refresh_current_weight(self: BougeotteProtocol) -> None:
        """Updates the quick setting without re-triggering on_weight_changed
        (see handler_block)."""
        row = self.progress_page.weight_row
        row.handler_block(self.weight_handler_id)
        row.set_value(current_weight(self.data))
        row.handler_unblock(self.weight_handler_id)

    # -- export / import -----------------------------------------------------

    def show_import_banner(self: BougeotteProtocol) -> None:
        """Shown once, on a launch that finds no data at all (a fresh
        Flatpak sandbox, most likely): points at the same import flow as
        the Data settings group below, instead of silently starting from
        zero for someone who used Bougeotte before and has an export to
        bring over."""
        banner = self.progress_page.data_file_banner
        banner.set_title(
            _("No data found. Used Bougeotte before? Import your old data.")
        )
        banner.set_button_label(_("Import…"))
        banner.connect("button-clicked", self.import_data)
        banner.set_revealed(True)

    def export_data(self: BougeotteProtocol, _button: Any) -> None:
        # No native file picker for export: a fixed path is enough (we
        # already know where to write), no need for the dialog.
        path = Path.home() / f"bougeotte-export-{date.today().isoformat()}.json"
        try:
            export_to(path, self.data)
            self.show_toast(_("Export successful: {path}").format(path=path))
        except OSError as exc:
            LOG.warning("Export failed: %s", exc)
            self.show_toast(_("Export failed (see the logs)."))

    def import_data(self: BougeotteProtocol, _button: Any) -> None:
        dialog = Gtk.FileDialog(title=_("Import data"))
        json_filter = Gtk.FileFilter()
        json_filter.add_pattern("*.json")
        json_filter.set_name(_("JSON files"))
        filters = Gio.ListStore(item_type=Gtk.FileFilter)
        filters.append(json_filter)
        dialog.set_filters(filters)
        dialog.open(self.win, None, self.on_import_file_chosen)

    def on_import_file_chosen(
        self: BougeotteProtocol, dialog: Any, result: Any
    ) -> None:
        try:
            gfile = dialog.open_finish(result)
        except GLib.Error as exc:
            if not exc.matches(Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED):
                LOG.warning("File picker failed: %s", exc)
                self.show_toast(_("File picker unavailable (see the logs)."))
            return
        if gfile is None:
            return
        path = gfile.get_path()
        if path is None:
            return
        self.import_file(Path(path))

    def import_file(self: BougeotteProtocol, path: Path) -> None:
        """path: JSON export file to import. A separate method so it is
        testable directly, without going through the file picker."""
        try:
            new_data = import_from(path)
        except (OSError, ValueError, KeyError, TypeError, UnicodeDecodeError) as exc:
            LOG.warning("Import failed: %s", exc)
            self.show_toast(
                _("Invalid or missing file, import cancelled. Nothing changed.")
            )
            return
        # Mandatory backup before replacing, same as for a format migration.
        try:
            backup_data_file("before-import")
        except OSError as exc:
            LOG.warning("Backup before import failed: %s", exc)
            self.show_toast(
                _("Could not back up your current data, import cancelled for safety.")
            )
            return
        self.data = new_data
        self.save_or_warn()
        self.refresh_settings()
        self.refresh_session_page()
        self.refresh_progress_page()
        # Otherwise a successful import from the first-launch prompt
        # (show_import_banner) would leave "No data found" displayed
        # right above the data it just imported.
        self.progress_page.data_file_banner.set_revealed(False)
        self.show_toast(_("Import successful."))

    def refresh_settings(self: BougeotteProtocol) -> None:
        """Resyncs the settings (Progress page) after a full replacement of
        self.data."""
        self.refresh_current_weight()
        p = self.progress_page
        p.weighing_reminder_row.handler_block(self.weighing_reminder_handler_id)
        p.weighing_reminder_row.set_active(self.data.get("weighing_reminder", False))
        p.weighing_reminder_row.handler_unblock(self.weighing_reminder_handler_id)
        p.session_reminder_row.handler_block(self.session_reminder_handler_id)
        p.session_reminder_row.set_active(self.data.get("session_reminder", False))
        p.session_reminder_row.handler_unblock(self.session_reminder_handler_id)

    # -- session history ------------------------------------------------------

    def delete_session(self: BougeotteProtocol, _button: Any, session_id: str) -> None:
        removed = None
        for i, s in enumerate(self.data["sessions"]):
            if s["id"] == session_id:
                removed = self.data["sessions"].pop(i)
                break
        if removed is None:
            return
        self.save_or_warn()
        self.rebuild_session_store()
        self.refresh_session_page()
        self.refresh_dynamic_blocks()
        self.show_toast(
            _("Session removed."),
            _("Restore"),
            lambda *_: self.restore_session(removed),
        )

    def restore_session(self: BougeotteProtocol, session: SessionDict) -> None:
        self.data["sessions"].append(session)
        self.data["sessions"].sort(key=lambda s: s["date"])
        self.save_or_warn()
        self.rebuild_session_store()
        self.refresh_session_page()
        self.refresh_dynamic_blocks()

    def rebuild_session_store(self: BougeotteProtocol) -> None:
        self.session_store.remove_all()
        for s in reversed(self.data["sessions"]):
            self.session_store.append(SessionItem(s))

    def create_session_row(self: BougeotteProtocol, item: SessionItem) -> Gtk.Widget:
        s = item.session
        row = SessionRow()
        d = session_date(s)
        emoji, name = SESSION_TYPES.get(s["type"], ("•", s["type"]))
        cal = session_kcal(s, self.data["weighings"])
        row.set_title(
            _("{date} · {minutes} min · level {levels}").format(
                date=format_date(d),
                minutes=session_minutes(s),
                levels=session_levels(s),
            )
        )
        row.set_subtitle(_("{name} · {kcal} kcal").format(name=name, kcal=cal))
        row.emoji_label.set_label(emoji)
        row.edit_button.connect(
            "clicked",
            self.open_edit_session,
            s["id"],
            session_minutes(s),
            s["phases"][0]["level"],
        )
        row.delete_button.connect("clicked", self.delete_session, s["id"])
        return row

    # -- weighing history ------------------------------------------------------

    def delete_weighing(
        self: BougeotteProtocol, _button: Any, weighing_id: str
    ) -> None:
        if len(self.data["weighings"]) <= 1:
            self.show_toast(_("There must always be at least one weighing left."))
            return
        removed = None
        for i, w in enumerate(self.data["weighings"]):
            if w["id"] == weighing_id:
                removed = self.data["weighings"].pop(i)
                break
        if removed is None:
            return
        self.save_or_warn()
        self.rebuild_weighing_store()
        self.rebuild_session_store()
        self.refresh_current_weight()
        self.refresh_dynamic_blocks()
        self.show_toast(
            _("Weighing removed."),
            _("Restore"),
            lambda *_: self.restore_weighing(removed),
        )

    def restore_weighing(self: BougeotteProtocol, weighing: WeighingDict) -> None:
        self.data["weighings"].append(weighing)
        self.data["weighings"].sort(key=lambda w: w["date"])
        self.save_or_warn()
        self.rebuild_weighing_store()
        self.rebuild_session_store()
        self.refresh_current_weight()
        self.refresh_dynamic_blocks()

    def rebuild_weighing_store(self: BougeotteProtocol) -> None:
        self.weighing_store.remove_all()
        for w in reversed(self.data["weighings"][-10:]):
            self.weighing_store.append(WeighingItem(w))

    def create_weighing_row(self: BougeotteProtocol, item: WeighingItem) -> Gtk.Widget:
        w = item.weighing
        row = WeighingRow()
        d = datetime.fromisoformat(w["date"])
        row.set_title(
            _("{date} · {weight} kg").format(date=format_date(d), weight=w["weight"])
        )
        row.edit_button.connect(
            "clicked", self.open_edit_weighing, w["id"], w["weight"]
        )
        row.delete_button.connect("clicked", self.delete_weighing, w["id"])
        return row

    # -- dynamic block (stats, program, chart, badges) ------------------

    def refresh_progress_page(self: BougeotteProtocol) -> None:
        self.rebuild_session_store()
        self.rebuild_weighing_store()
        self.refresh_dynamic_blocks()

    def _clear(self: BougeotteProtocol, box: Any) -> None:
        child = box.get_first_child()
        while child is not None:
            next_child = child.get_next_sibling()
            box.remove(child)
            child = next_child

    def refresh_dynamic_blocks(self: BougeotteProtocol) -> None:
        # Two separate containers, not one: the intended display order
        # (stats, program, chart, weighing history, badges, session
        # history) interleaves this dynamic block with the two history
        # lists, which live in between in progress_page.ui.
        p = self.progress_page
        self._clear(p.dynamic_box)
        st = stats(self.data["sessions"], self.data["weighings"])
        p.dynamic_box.append(self.build_stats_block(st))
        p.dynamic_box.append(self.build_program_block())
        p.dynamic_box.append(self.build_weight_chart_block())
        self._clear(p.badges_box)
        p.badges_box.append(self.build_badges_block())

    def build_stats_block(self: BougeotteProtocol, st: Stats) -> Gtk.Widget:
        row = Gtk.Box(spacing=8, homogeneous=True)
        values = [
            (format_number(st.total), _("sessions")),
            (format_number(st.minutes), _("minutes")),
            (format_number(st.kcal), _("kcal (est.)")),
            (f"{st.this_week}/{SESSIONS_PER_WEEK}", _("this week")),
        ]
        for value, caption in values:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            box.add_css_class("card")
            box.add_css_class("stat")
            box.append(label(value, classes=("stat-value",)))
            box.append(label(caption, classes=("caption", "dim-label")))
            row.append(box)
        return row

    def build_program_block(self: BougeotteProtocol) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.append(label(_("Program (4 weeks)"), classes=("heading",), xalign=0))
        grid = Gtk.Grid(row_spacing=8, column_spacing=8, halign=Gtk.Align.CENTER)
        n = completed_program_count(
            self.data["sessions"], self.data.get("program_start")
        )
        for week, (minutes, level, _level_range) in enumerate(PROGRAM):
            grid.attach(
                label(_("W{week}").format(week=week + 1), classes=("heading",)),
                0,
                week,
                1,
                1,
            )
            for j in range(SESSIONS_PER_WEEK):
                idx = week * SESSIONS_PER_WEEK + j
                cell = label(classes=("cell",))
                reference = _("Week {week}, session {session}").format(
                    week=week + 1, session=j + 1
                )
                if idx < n:
                    cell.set_label("✓")
                    cell.add_css_class("done")
                    accessible_text = _("{reference}: done").format(reference=reference)
                elif idx == n:
                    cell.set_label("▶")
                    cell.add_css_class("current")
                    accessible_text = _("{reference}: to do now").format(
                        reference=reference
                    )
                else:
                    accessible_text = _("{reference}: not done yet").format(
                        reference=reference
                    )
                cell.update_property([Gtk.AccessibleProperty.LABEL], [accessible_text])
                grid.attach(cell, j + 1, week, 1, 1)
            grid.attach(
                label(
                    _("{minutes} min · lvl. {level}").format(
                        minutes=minutes, level=level
                    ),
                    classes=("caption", "dim-label"),
                    xalign=0,
                ),
                SESSIONS_PER_WEEK + 1,
                week,
                1,
                1,
            )
        box.append(grid)
        total = len(PROGRAM) * SESSIONS_PER_WEEK
        if n >= total:
            text = _(
                "🏆 Program complete! Maintenance sessions since: {count}."
            ).format(count=n - total)
        else:
            text = _(
                "{done}/{total} program sessions. Gentle and short sessions "
                "count toward your total, but do not advance this grid."
            ).format(done=n, total=total)
        box.append(
            label(
                text,
                classes=("caption", "dim-label"),
                wrap=True,
                justify=Gtk.Justification.CENTER,
            )
        )
        restart_button = Gtk.Button(
            label=_("Restart the program (week 1)"), halign=Gtk.Align.CENTER
        )
        restart_button.add_css_class("flat")
        restart_button.connect("clicked", self.restart_program)
        box.append(restart_button)
        return box

    def restart_program(self: BougeotteProtocol, _button: Any) -> None:
        previous = self.data.get("program_start")
        self.data["program_start"] = datetime.now().replace(microsecond=0).isoformat()
        self.save_or_warn()
        self.refresh_session_page()
        self.refresh_dynamic_blocks()
        self.show_toast(
            _("Program restarted at week 1."),
            _("Undo"),
            lambda *_: self.undo_restart_program(previous),
        )

    def undo_restart_program(self: BougeotteProtocol, previous: str | None) -> None:
        self.data["program_start"] = previous
        self.save_or_warn()
        self.refresh_session_page()
        self.refresh_dynamic_blocks()

    def build_weight_chart_block(self: BougeotteProtocol) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.append(label(_("Weight over time"), classes=("heading",), xalign=0))
        trend = weight_trend(self.data["weighings"])
        if len(trend) < 2:
            box.append(
                label(
                    _("Not enough weighings yet for a chart."),
                    classes=("caption", "dim-label"),
                )
            )
            return box
        card = Gtk.Box()
        card.add_css_class("card")
        card.add_css_class("padded-card")
        area = Gtk.DrawingArea(content_height=140, hexpand=True, vexpand=False)
        area.set_draw_func(self.draw_weight_chart, trend)
        card.append(area)
        box.append(card)
        recent = trend[-1].weight
        box.append(
            label(
                _("Current trend (7-day average): {weight:.1f} kg").format(
                    weight=recent
                ),
                classes=("caption", "dim-label"),
            )
        )
        return box

    def draw_weight_chart(
        self: BougeotteProtocol,
        _area: Any,
        cr: Any,
        width: int,
        height: int,
        trend: list[WeightPoint],
    ) -> None:
        margin = 8
        values = [p.weight for p in trend]
        lo, hi = min(values), max(values)
        if hi == lo:
            hi = lo + 1
        cr.set_source_rgba(0.208, 0.517, 0.894, 1.0)  # GNOME accent blue
        cr.set_line_width(2.5)
        for i, value in enumerate(values):
            x = margin + (width - 2 * margin) * i / max(1, len(values) - 1)
            y = height - margin - (height - 2 * margin) * (value - lo) / (hi - lo)
            if i == 0:
                cr.move_to(x, y)
            else:
                cr.line_to(x, y)
        cr.stroke()

    def build_badges_block(self: BougeotteProtocol) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        earned_ids = {b.id for b in current_badges(self.data)}
        box.append(
            label(
                _("Badges ({earned}/{total})").format(
                    earned=len(earned_ids), total=len(BADGES)
                ),
                classes=("heading",),
                xalign=0,
            )
        )
        flow = Gtk.FlowBox(
            selection_mode=Gtk.SelectionMode.NONE,
            homogeneous=True,
            min_children_per_line=3,
            max_children_per_line=4,
            row_spacing=8,
            column_spacing=8,
        )
        for badge in BADGES:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            card.add_css_class("card")
            card.add_css_class("badge")
            if badge.id not in earned_ids:
                card.add_css_class("locked")
            card.append(label(badge.emoji, classes=("badge-emoji",)))
            card.append(
                label(
                    badge.name,
                    classes=("caption-heading",),
                    wrap=True,
                    justify=Gtk.Justification.CENTER,
                    max_width_chars=12,
                )
            )
            card.append(
                label(
                    badge.condition,
                    classes=("caption", "dim-label"),
                    wrap=True,
                    justify=Gtk.Justification.CENTER,
                    max_width_chars=12,
                )
            )
            flow.append(card)
        box.append(flow)
        return box
