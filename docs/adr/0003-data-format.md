# ADR 0003: a single versioned JSON file, rather than a database

- **Date**: 2026-11-27
- **Status**: accepted

## Context

Bougeotte stores a few dozen entries total (sessions, weighings), for a
single user, on a single machine, with no concurrent access and no
synchronisation between devices. SQLite or any other embedded database
would add a dependency and a schema-migration story for data this
small and this simple.

## Decision

One file, `~/.local/share/bougeotte/data.json`, holding everything
(weighings, sessions, reminder state, program start date). A `version`
field is present from the start; every session and weighing carries a
stable short identifier (`generate_id()`), so two entries sharing the
same date are never confused with each other.

Writes are atomic: a temporary file in the same directory, write,
`flush`, `os.fsync` on the file, `os.replace`, then `os.fsync` on the
directory's own file descriptor. Without that last directory `fsync`,
the rename itself could still be lost on a power cut, leaving the
atomicity guarantee only theoretical.

Every format change is a new `version` number with its own migration
function (`migrate_v1_to_v2`, `migrate_v2_to_v3`), tested against
crafted example files for each version (`tests/data/formats/`). A
migration always backs up the file as it was on disk first
(`backup_data_file`); if the backup fails, the migration is abandoned
rather than risking the only copy of the data. A file whose `version`
is newer than the running build understands is rejected outright
instead of being read as if it were current.

## Consequences

- Data stays readable and fixable by hand, which matters for an app
  that holds its own author's weight and session history
- No additional runtime dependency
- The three validation layers stay distinct: migrations accept
  whatever shape the historical format actually had (loosely typed,
  `dict[str, Any]` at the JSON boundary); `validate_and_normalize` is
  the one place untrusted JSON becomes a real `AppData`, after which
  `core/` works only with proper `TypedDict`/`dataclass` types, no
  `cast`, no `Any`
- This choice would have to be reopened if Bougeotte ever needed to
  sync across machines, which is out of scope by design
  (`CONTRIBUTING.md`, "Scope")
