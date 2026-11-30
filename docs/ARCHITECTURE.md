# Architecture

Where things live, and why. Updated whenever the structure changes.

---

## The rule that matters

**`core/` knows nothing about the graphical interface.** No file under
`core/` imports `gi`, GTK, Adw or Gdk. If a function needs GTK, it does
not belong in `core/`. The reasoning is in
[`docs/adr/0002-core-ui-separation.md`](adr/0002-core-ui-separation.md).

---

## Layout

```
bougeotte/
├── bougeotte.py                Dev-mode launcher: adds src/ to sys.path
├── src/
│   ├── bougeotte.in             Installed launcher, configured by Meson
│   └── bougeotte/
│       ├── core/                Business logic, zero gi
│       │   ├── data.py          XDG paths, load/save, migrations, import/export
│       │   ├── calculations.py  Pure logic: kcal, program, badges, reminders, stats
│       │   └── timer.py         Session timer: pause, phases, injectable clock
│       ├── ui/                  Everything that touches GTK
│       │   ├── _gi.py           The one `import gi`; falls back to None if missing
│       │   ├── _protocol.py     Protocol describing the combined Bougeotte class
│       │   ├── templates.py     Gtk.Template widget classes, loaded from the .ui files below
│       │   ├── constants.py     APP_ID, APP_VERSION
│       │   ├── app.py           The Bougeotte class: lifecycle, window, entry point
│       │   ├── session_page.py  Today tab: timer, phases, manual entry
│       │   ├── progress_page.py Progress tab: history, stats, export/import, settings
│       │   ├── dialogs.py       About dialog, crash-recovery dialogs
│       │   └── *.ui             One per composite widget, same base name
│       ├── __init__.py          Re-exports core for direct use (bougeotte.kcal(...))
│       ├── __main__.py          `python -m bougeotte` entry point
│       └── locale/fr/LC_MESSAGES/bougeotte.mo  Compiled by Meson, never committed
├── data/
│   ├── io.github.vertours.Bougeotte.desktop
│   ├── io.github.vertours.Bougeotte.metainfo.xml
│   ├── icons/hicolor/{scalable,symbolic}/apps/
│   └── screenshots/
├── po/                          fr.po, meson.build
├── tests/                       pytest: core/ and the gi-free parts of ui/
├── build-aux/flatpak/           Manifest, lint exceptions
├── docs/
├── meson.build, meson.options
└── pyproject.toml               ruff, mypy and pytest configuration
```

---

## What each module does

### `core/data.py`
XDG paths (`~/.local/share/bougeotte/data.json`, format v3), atomic
save (temp file, `fsync`, rename, directory `fsync`), the v1→v2→v3
migrations, JSON-boundary validation (`validate_and_normalize`), export
and import, and the crash-recovery session marker
(`write_session_marker`/`read_session_marker`). See
[`docs/adr/0003-data-format.md`](adr/0003-data-format.md).

`is_first_launch()` is the one function that must run *before* `load()`:
`load()` always leaves a data file behind, even an empty one, so a
second check right after would never see a sandbox that genuinely had
nothing on disk.

### `core/calculations.py`
Pure functions over `AppData`: the day's recommended session
(`todays_session`), calorie estimates, the 4-week program grid, badge
unlocking, reminder timing, the weight trend. No side effect, nothing
mutated — every function takes data in and returns a result.

### `core/timer.py`
The running/paused session as a small state machine, with an injectable
clock (`Callable[[], float]`) so tests advance time without sleeping.
Builds the periodic marker snapshot persisted by `session_page.py`.

### `ui/_gi.py`
The only place `gi` is imported. Every name falls back to `None` on
`ImportError`/`ValueError` (missing GTK, or a `gi.require_version`
mismatch), so the rest of `ui/` imports freely; `main()` checks
`Adw is None` and prints an actionable message instead of crashing.

### `ui/templates.py`
One `Gtk.Template`-decorated class per `.ui` file, declaring only its
template children. No behaviour here: that stays in `app.py`/
`session_page.py`/`progress_page.py`/`dialogs.py`, which reach into
these through the children they need.

### `ui/app.py`, `session_page.py`, `progress_page.py`, `dialogs.py`
Split by topic, combined into one `Bougeotte` class as mixins
(`class Bougeotte(SessionPageMixin, ProgressPageMixin, DialogsMixin)`)
so they share one instance's state (`self.data`, `self.win`, `self.timer`...)
while staying readable as separate files. `ui/_protocol.py` is the
`Protocol` each mixin type-checks `self` against, so mypy sees the full
composed class from any one file without the mixins actually inheriting
from each other.

### Packaging (`data/`, `po/`, `build-aux/flatpak/`, `meson.build`)
Meson installs the `bougeotte` package as application data under
`<datadir>/bougeotte/bougeotte` (not into the interpreter's
site-packages) and generates a thin launcher script
(`src/bougeotte.in`) that puts that directory on `sys.path`. `po/fr.po`
compiles to a `.mo` at build time (`i18n.gettext()`, redirected to
`core/data.py`'s own lookup path via `install_dir`) and is never
committed. The Flatpak manifest
(`build-aux/flatpak/io.github.vertours.Bougeotte.yml`) wraps that same
Meson build on the `org.gnome.Platform`/`Sdk` runtime; see
[`docs/adr/0001-flatpak-only.md`](adr/0001-flatpak-only.md).
