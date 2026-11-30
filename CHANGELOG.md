# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-11-30

First public release. Versions 0.1.0 to 0.5.0 were developed in a
private repository; this is the first version released publicly, and
the feature set is now frozen (maintenance only from here).

### Removed

- `installer.sh`, the non-Flatpak install script. The Flatpak build
  (see `README.md`, "Flatpak") replaces it.

### Changed

- Internal: `README.md` (English, with screenshots) replaces
  `LISEZMOI.md`; added `docs/ARCHITECTURE.md`, three ADRs
  (`docs/adr/`) and `SECURITY.md`.

## [0.5.0] - 2026-11-30

### Added

- Flatpak packaging (`io.github.vertours.Bougeotte`), built with Meson:
  `.desktop` file, AppStream metainfo with screenshots, an app icon and a
  symbolic icon, and a manifest on the `org.gnome.Platform`/`Sdk` 51
  runtime with minimal sandbox permissions (no `--filesystem`).
- A fresh launch that finds no data at all (a Flatpak's sandbox starts
  empty, separate from an earlier non-Flatpak install's
  `~/.local/share/bougeotte/`) now opens on the Progress tab with a
  banner pointing at the existing Import flow, instead of silently
  starting the 4-week program from zero.
- CI: a `meson` job (setup/compile/test, including `desktop-file-validate`
  and `appstreamcli validate`) and a `flatpak` job (manifest lint, then a
  build) on every push and pull request.

### Changed

- Internal: the compiled French catalogue (`bougeotte.mo`) is no longer
  committed; Meson compiles it from `po/fr.po` at build time. The test
  that checked the committed file against `po/fr.po` has no object left
  and is removed.

## [0.4.0] - 2026-11-30

### Changed

- Internal: `core/` now uses real `TypedDict`/`dataclass` types throughout
  instead of `dict[str, Any]`, with no `cast` left; the last remaining
  French identifiers in `core/` (today's-session fields, stats fields,
  badge ids, the weight-trend key, the session marker's keys, a CSS
  class) are now English.
- Internal: recording a finished session (building the entry, detecting a
  week or program milestone, computing newly unlocked badges) now lives in
  `core/`, with tests; the interface only renders the result.
- Internal: the `gi`/PyGObject import is now exempted from `mypy` via a
  `[[tool.mypy.overrides]]` entry instead of inline `# type: ignore`
  comments, so the check stays accurate whether PyGObject is installed in
  the environment running `mypy` or not.
- Internal: `src/bougeotte/ui/__init__.py` (1,314 lines) is now a
  package split by topic (`app.py`, `session_page.py`, `progress_page.py`,
  `dialogs.py`), combined into one `Bougeotte` class as mixins.
- Internal: the session marker's `mode` field is now English
  (`"program"`/`"gentle"`/`"free"`, a `Literal` type), with the old French
  values still understood on read (translated once, like the marker's
  keys already were).

### Fixed

- A session interrupted by an unplanned shutdown (crash, power loss) could
  be silently lost: it was offered through a toast that cleared the saved
  marker before an answer could arrive, so missing the 4-second window
  meant losing it for good. Replaced with a proper dialog (`Resume` /
  `Discard`, or `Add` / `Ignore` for a session the app was closed too long
  to still offer resuming); the marker is now cleared only once answered,
  so closing the dialog without choosing brings the same question back at
  the next launch instead of discarding anything.
- A session that ran uninterrupted (never paused) and then crashed could
  lose all of its progress instead of being offered for recording: the
  persisted marker's accumulated time was only ever refreshed at
  start/pause/resume, so an uninterrupted run always looked like "0
  minutes elapsed" to the crash-recovery check. The marker is now
  refreshed about once a minute while a session runs, so a crash loses at
  most that last partial minute instead of everything.
- The weight-chart card lost its padding when `ui/__init__.py` was split
  into modules (a CSS rename from an earlier commit on the same chantier
  was accidentally reverted in the split).

## [0.3.0] - 2026-11-27

### Added

- Keyboard shortcuts for starting, pausing and finishing a session, and
  for quitting the app.
- A primary menu button with an "About Bougeotte" entry.

### Changed

- The interface is now built from `.ui` template files (`Gtk.Template`)
  instead of being constructed entirely in Python, and the session and
  weighing history lists are now backed by `Gio.ListStore` instead of
  being torn down and rebuilt on every change.
- Importing data now goes through a native file picker instead of typing
  a path by hand.
- An unreadable data file is now shown as a persistent banner instead of
  a toast that disappears after 4 seconds.
- Internal: every user-facing string is now source English, translated
  through `gettext` (`po/fr.po`). No user-visible behaviour change: the
  interface still runs in French, now through the compiled French
  catalog instead of hardcoded French literals.

### Fixed

- The weighing and session edit/add popovers no longer risk being left
  detached from the window: they are now proper dialogs.

## [0.2.0] - 2026-11-27

### Changed

- License: switched from MIT to GPL-3.0-or-later.
- Minimum Python version raised to 3.13. The floor is chosen freely: the
  app is distributed as a Flatpak only, so a host distribution's packaged
  Python version does not matter.
- Internal: all business logic (data storage, calculations, and a new pure
  session timer) now lives in `src/bougeotte/core/`, with no `gi` import,
  full type annotations checked by `mypy --strict`, and 100% branch test
  coverage. No user-visible behaviour change.
- Data format bumped to v3: the stored JSON keys are now in English
  (`pesees` -> `weighings`, `seances` -> `sessions`, `poids` -> `weight`,
  `niveau` -> `level` in phases, and the reminder/program-restart fields),
  session type values are now in English too (`douce` -> `gentle`,
  `courte` -> `short`, `libre` -> `free`; `complete` is unchanged), and
  every session and weighing now has a stable identifier. Existing files
  migrate automatically, with a backup taken first. No user-visible
  behaviour change beyond the bug fixes below.

### Fixed

- `save()` now calls `fsync` on both the data file and its directory: a
  power loss right after a write could previously leave an empty or
  half-written file, or even lose the rename meant to make the write
  atomic.
- A data file whose version is newer than this build understands is now
  rejected explicitly instead of being read as if it were current.
- An unreadable data file that could not be backed up no longer risks
  being overwritten by fresh empty data: the original is now left
  untouched on disk until a backup copy is confirmed.
- Deleting or editing a session or a weighing now matches by its stable
  identifier instead of by date: two entries sharing the same date could
  previously affect the wrong one.
- `session_minutes()` no longer turns a whole-number minute count into a
  float: a session's minutes could display as "15.0 min" instead of
  "15 min" once the data went through the v3 migration.
- The "one level down" advice after a short session used to disappear if a
  gentle or free-pedaling session happened in between; it now correctly
  looks at the last program-relevant session.
- No more fake weighing recorded on first launch.
- Adding a past session through the calendar no longer accepts a future
  date.
- A session marker found stale on startup (the app was closed or crashed
  while a session was running) is no longer registered automatically as a
  fictional full-length session: it is now proposed for confirmation, with
  only the time known to have actually elapsed and its real approximate
  start date.
- The weighing reminder now also fires for someone who has never weighed
  in: weight feeds the kcal estimate, so skipping the reminder in that
  case was never correct.
