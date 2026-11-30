# Contributing to Bougeotte

This file is the single home of the repository conventions. The agent
working on this repo follows it too; `CLAUDE.md` only points here.

## Scope

Bougeotte tracks one person's use of a desk elliptical bike against a
specific 4-week program, plus free pedaling on top of it. Requests that add
social features, coaching, gamification beyond the existing badges, or
support for other exercise equipment are out of scope by design.

## Architecture

- `src/bougeotte/core/` (`data.py`: storage, validation, migrations;
  `calculations.py`: pure logic (calories, program, badges, reminders);
  `timer.py`: the session timer, pause, phases, automatic end) imports no
  `gi`, GTK, Adwaita or Gdk. It stays testable without a display.
- `src/bougeotte/ui/` holds everything GTK: window and pages loaded from
  `.ui` files through `Gtk.Template` (see `templates.py`), behaviour split
  by topic (`app.py`, `session_page.py`, `progress_page.py`, `dialogs.py`),
  combined into one `Bougeotte` class as mixins so they share one
  instance's state while staying readable as separate files.

## Development setup

Meson builds and packages the Flatpak (`meson.build`, `meson setup build &&
meson compile -C build`); `meson test -C build` also runs the pytest suite
and validates `.desktop`/metainfo. Day to day, running straight from the
source tree is still the quickest loop and needs no build step:

```
pip install --group dev   # pip 25.1+ ; pinned versions in pyproject.toml
python3 bougeotte.py
```

PyGObject (`gi`) comes from the system either way; there is no package
dependency to install for it.

## Checks before a pull request

```
ruff check bougeotte.py src/ tests/
ruff format --check bougeotte.py src/ tests/
mypy
pytest --cov
```

`mypy --strict` is a blocking check in CI, on all of `src/bougeotte`
(`core/` and `ui/`).

## Code style

- No comment that paraphrases the code. If a comment states what a line
  does, fix the name or the structure instead.
- A comment is expected when it carries something the code cannot: the
  reason for a counter-intuitive choice, or a reference to a known bug in
  `docs/internal/REVUE_CODE.md`.
- One-line docstrings for modules, classes and functions. Longer only when
  the why does not fit anywhere else.
- Comments, docstrings, commit descriptions and PR titles are in English,
  the same convention as Rature.
- Every user-visible string is English source text marked for translation
  with `gettext` (`_()`), with no em dash (parentheses instead); the
  French translation lives in `po/fr.po`, compiled to the `.mo` catalog
  the app actually loads (see `CLAUDE.md`, section 3).

## Commits

[Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/),
with an English type and an English, imperative description.

```
<type>(<optional scope>): <imperative description>

<optional body: the why, not the what>
```

| Type | Use for |
|---|---|
| `feat` | a user-visible feature |
| `fix` | a bug fix |
| `refactor` | a behaviour-preserving rewrite |
| `test` | adding or fixing tests |
| `docs` | documentation only |
| `build` | tooling, packaging, dependencies |
| `ci` | continuous integration |
| `chore` | misc work with no effect on shipped code |

- One intent per commit. If the description needs an "et", it is probably
  two commits.
- The body explains why; the diff already shows what.

## Branches and merging

- One branch per task, prefixed with the commit type: `feat/`, `fix/`,
  `refactor/`, `build/`, `ci/`, `docs/`, `test/`, `chore/`.
- Merge through a pull request, never a direct push to `main`.
- Squash merge, one commit per pull request. History stays linear.

## Versioning

Semantic versioning, still before `1.0.0`. As the project grows, majors are
expected to become milestone-driven, as called out in
`docs/internal/ROADMAP.md`, the same way as Rature.

## Data safety

`data.json` (format version 3) must never be lost or silently corrupted. Any
change to its format needs a new version number, a migration function, and
a backup of the file taken before the migration runs. Tests use only
temporary directories and invented values, never the real file at
`~/.local/share/bougeotte/`.

## License

By contributing you agree that your contributions are licensed under
GPL-3.0-or-later.
