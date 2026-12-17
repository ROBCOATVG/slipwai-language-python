MINOR

**A service on SQLite has a seed door, so a story's given events can be loaded into it.** The door came only
with Postgres, and a project on the embedded store could not seed a slice whose story gives events that
nothing built yet writes: Try it said *no seed door yet*, failed the story, and the slice could not merge
however well its demo went. `scripts/seed_sqlite.py` now arrives with SQLite, and the Makefile's
`seed-<service> FILE=<json>` runs it. It opens the file the app opens, named by `EVENT_STORE_PATH` with the
same default, and appends through the event-store port as the Postgres door does; the app may be running
while it does, and nothing has to be started first. The target comes from slipwai's core, from the release
that reads a store's own door.

**Both doors share one spelling of what a given is.** Checking the file, the identity that makes a replay
record nothing twice, and the append at the stream's current version moved to `scripts/seed_given.py`,
written against the port, which both `scripts/seed.py` and `scripts/seed_sqlite.py` import.

**Catch-up.** `slipwai migrate` brings `scripts/seed_given.py` to every event-sourced Python service, and
`scripts/seed_sqlite.py` and the `seed-<service>` target to one on SQLite. On Postgres `scripts/seed.py` is
replaced by the shorter one that imports `seed_given.py`, and behaves as before.
