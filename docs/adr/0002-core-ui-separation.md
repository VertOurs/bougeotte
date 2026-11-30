# ADR 0002: strict separation between core and ui

- **Date**: 2026-11-27
- **Status**: accepted

## Context

Before chantier 2, business rules (session timing, calorie estimates,
the 4-week program, badges, data loading and saving) lived mixed into
the GTK interface code. Direct consequence: nothing could be tested
without a display, and a bug was reproduced by clicking through the
app rather than by running a test.

This limit is structural and cannot be worked around in a project
developed with the assistance of an agent: an agent can run `pytest`,
it cannot judge a visual rendering (see `CLAUDE.md`, section 6).

## Decision

No file in `src/bougeotte/core/` imports `gi`, GTK, Adw or Gdk. If a
function needs GTK, it does not belong in `core/`. No exceptions.

`ui/` contains no business rule. It displays the state `core/`
computes and forwards the user's actions back into `core/` functions.
The session timer (`core/timer.py`) takes an injectable clock
specifically so it can be driven in tests without actually waiting.

## Consequences

- `core/` is tested in continuous integration, without a display
  server, and kept at 100% branch coverage. The `test-python` CI job
  installs no `gi`/PyGObject at all, so an accidental import in
  `core/` would fail the whole job outright, not just look wrong on
  review; a dedicated static-scan test (Rature has one) would catch it
  even faster and is tracked as a backlog item (`docs/internal/
  ROADMAP.md`)
- `core/` is fully annotated and checked with `mypy --strict`; `ui/`
  goes through PyGObject's dynamic bindings, which mypy cannot verify
  without stubs, but is still checked for everything it can see
  (signatures, non-`gi` logic)
- The interface can be rewritten (it already was once, chantier 4,
  moving from hand-built widgets to `Gtk.Template` `.ui` files) without
  touching the rules
- Permanent constraint: any temptation to write a business condition
  inside a GTK signal handler must be refused and moved to `core/`
  instead
