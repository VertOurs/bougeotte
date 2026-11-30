# ADR 0001: Flatpak only, never Flathub

- **Date**: 2026-11-26
- **Status**: accepted

## Context

Flathub was a candidate distribution channel, for its visibility and
automatic updates. Flathub's policy, tightened on 29 May 2026, forbids
any AI-generated or AI-assisted content in the application and in the
submission itself: manifest, metadata, patches, build scripts, pull
request text. It is not retroactive and makes exceptions for mature,
well-maintained projects, which does not describe a project just
starting. GNOME Circle suspended new submissions on 30 May 2026.

Bougeotte is developed with the assistance of an agent. The same
reasoning that led Rature (a sibling project by the same author) to
reject Flathub in favor of a self-hosted repository applies here, but
with one difference: Bougeotte tracks a single person's own use of a
desk elliptical bike against a specific 4-week program, not a general
tool meant to reach a wide audience. The extra infrastructure a
self-hosted repository needs (a signing key critical enough that losing
it blocks every future update, a landing page, static deltas) buys
visibility this project has no use for.

## Decision

Flatpak, built locally and attached as a `.flatpak` bundle to GitHub
releases once the repository is public (chantier 7). No Flathub, no
self-hosted repository, no automatic updates. No other packaging format
either (no native distribution packages): a single, well-tested install
path is simpler to keep correct than several thinly maintained ones.

## Consequences

- No automatic updates: a release means downloading and reinstalling a
  new bundle
- No visibility in GNOME Software or any app store
- No GPG signing key to protect, no repository infrastructure to keep
  available
- Flathub's quality requirements are followed anyway where they cost
  nothing extra (manifest lint, minimal sandbox permissions, no
  `--filesystem`): they serve maintainability as much as compliance
- Revisit if Bougeotte is ever meant for anyone beyond its author, which
  is not the current scope (see `CONTRIBUTING.md`, "Scope")
