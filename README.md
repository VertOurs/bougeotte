<div align="center">

# Bougeotte

<img src="data/icons/hicolor/scalable/apps/io.github.vertours.Bougeotte.svg" width="96" height="96" alt="Bougeotte icon">

**A playful tracker for a desk elliptical bike, built for one person's own use.**

[![CI](https://github.com/VertOurs/bougeotte/actions/workflows/ci.yml/badge.svg)](https://github.com/VertOurs/bougeotte/actions/workflows/ci.yml)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue.svg)](LICENSE)

</div>

## What it is

Bougeotte follows one person's use of a desk elliptical bike: a 4-week
program of timed sessions, plus free pedaling on top of it with no
objective, because moving is the point more than hitting a target.
Today's session is already set for you; start it, pause it, or pick a
gentle 5-minute session instead on a low-energy day. A session ended
early still counts, and the next one is suggested a notch lower.

Progress is tracked across the program's weeks, with badges for
milestones reached, a full session history, and an optional weight log.
Everything stays in a single local file; nothing is sent anywhere.

This is not a general fitness tracker: it is scoped tightly to one
device and one program, by design (see
[CONTRIBUTING.md](CONTRIBUTING.md), "Scope").

## Screenshots

![The Today tab](data/screenshots/today.png)
![The Progress tab, first launch](data/screenshots/progress.png)

## Installing

Download `bougeotte.flatpak` from the
[latest release](https://github.com/VertOurs/bougeotte/releases/latest),
then:

```
flatpak install bougeotte.flatpak
```

A Flatpak's sandbox starts with no data: on first launch, a banner on
the Progress tab offers to import an export from an earlier,
non-Flatpak install. Outside the sandbox (running from source, see
below), Bougeotte still renames an even older `~/.local/share/pedale/`
directory to `~/.local/share/bougeotte/` by itself on first launch, a
leftover from Bougeotte's own earlier name, Pédale.

## Status

Finished and maintained: the feature set is frozen. Maintenance only
from here (the GNOME runtime once a year, and fixes).
[CHANGELOG.md](CHANGELOG.md) lists every release.

## Engineering

- **Business logic apart from the interface.** `src/bougeotte/core/`
  never imports `gi`/GTK/Adwaita, checked with `mypy --strict` and
  covered at 100%, branches included. See
  [`docs/adr/0002-core-ui-separation.md`](docs/adr/0002-core-ui-separation.md).
- **Interface loaded from `.ui` templates** (`Gtk.Template`), not built
  up in Python.
- **Data that survives a crash.** One JSON file, written atomically
  (temp file, `fsync`, rename, then `fsync` of the directory). See
  [`docs/adr/0003-data-format.md`](docs/adr/0003-data-format.md).
- **A versioned format.** Each migration is tested on crafted files, the
  data file is backed up before one runs, and a file written by a newer
  version is refused rather than silently accepted.
- **Flatpak only, deliberately.** See
  [`docs/adr/0001-flatpak-only.md`](docs/adr/0001-flatpak-only.md).
- **A pinned CI.** Actions by commit hash, development tools by exact
  version, the Flatpak build container by digest — all resolved by hand
  against each tool's own documentation at the time, not from memory.

Built with AI assistance (Claude Code); I write the specification,
review every change, and merge it.

Design decisions are recorded in [`docs/adr/`](docs/adr/); the roadmap
lives under `docs/internal/` (in French, my working language for
planning). The architecture is
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Building from source

Requires Meson, Ninja, GTK 4, libadwaita, GObject Introspection,
gettext, and Python 3.13 or newer (see `flake.nix` for a known-good set
of versions under Nix).

```
meson setup build
meson compile -C build
meson install -C build
```

Run the checks:

```
meson test -C build
pip install --group dev   # pip 25.1 or newer
pytest --cov
```

The full list, lint included, is in [CONTRIBUTING.md](CONTRIBUTING.md).

### Flatpak

```
flatpak-builder --user --install --force-clean build-flatpak \
  build-aux/flatpak/io.github.vertours.Bougeotte.yml
flatpak run io.github.vertours.Bougeotte
```

### Running without installing

```
python3 bougeotte.py
```

On NixOS, `flake.nix` provides a matching GTK 4/libadwaita environment:

```
nix develop -c python3 bougeotte.py
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Security

See [SECURITY.md](SECURITY.md).

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
