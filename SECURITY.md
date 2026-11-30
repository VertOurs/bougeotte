# Security policy

## Supported versions

Only the latest release receives security fixes. Bougeotte has no
automatic updates (`docs/adr/0001-flatpak-only.md`): a release means
downloading and reinstalling a new `.flatpak` bundle, or rebuilding
from source.

## Reporting a vulnerability

This repository is currently private, visible only to its author: there
is no public reporting channel yet. Once it goes public (chantier 7, see
`docs/internal/ROADMAP.md`), please do not open a public issue instead
— use the **Security** tab of this repository, then **Report a
vulnerability**.

Include what you found, how to reproduce it, and the Bougeotte version
(**About Bougeotte** in the main menu, or
`flatpak info io.github.vertours.Bougeotte`).

## What to expect

Bougeotte is maintained by one person, for their own use. You will get
an acknowledgement within seven days. There is no committed delay for a
fix; you will be kept informed of progress, and credited in the release
notes unless you prefer otherwise.

## Scope

In scope: the application itself, how it stores your data (file
permissions, atomic writes, migrations), and the packaging files
(Flatpak manifest, Meson build).

Out of scope: vulnerabilities in the GNOME runtime, GTK, libadwaita or
Python. Report those to their upstream projects.
