#!/usr/bin/env python3
"""The seed door on SQLite: append the events a slice's `try-it.json` *gives*, through its port.

    make seed-<service> FILE=<json>

The file is a list of `{"stream", "event", "data"}`: the events a story needs that the slice
which would have written them has not been built yet — a view seeded to a state, so a person can
judge it before its producers exist. They go in the way every event goes in: through this
service's event-store port, at the stream's current version, each attributed to a system actor
and to one correlation id for the run. Never through an HTTP route — this is a process that opens
the log's own file, and the app serves no door. **A replay records nothing twice**:
`scripts/seed_given.py` says how, for every store's door.

**It opens the file the app opens.** `EVENT_STORE_PATH` is read the way `settings.py` reads it,
with the same default, from the directory `make` runs in — which is where `make dev` starts the
app. The app may be running: SQLite's write-ahead log lets a second process append, and this waits
a few seconds for the write lock rather than failing on a save the app is in the middle of.

A plain script beside the service rather than a module inside its package, for the reason
`scripts/seed.py` is: application code must never be able to import the door.
"""

from __future__ import annotations

import os
import sqlite3
import sys

from seed_given import Moved, read_given, seed_given

#: Where `settings.py` puts the log when nothing says otherwise.
DEFAULT_PATH = "./events.sqlite3"
#: How long this waits for the app to finish a save of its own, in milliseconds.
BUSY_TIMEOUT = 5000


def main(arguments: list[str]) -> int:
    if not arguments:
        print(
            "seed: give the file of events to append — make seed-<service> FILE=<json>",
            file=sys.stderr,
        )
        return 1
    given = read_given(arguments[0])
    location = os.environ.get("EVENT_STORE_PATH") or DEFAULT_PATH

    # Imported after the file is read, so a missing or malformed file is reported before the
    # package is — and the package is importable only from the environment the gate built.
    from delivery_starter.adapters.driven.event_store_sqlite import open_sqlite_event_store

    store = open_sqlite_event_store(location)
    try:
        store.connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT}")
        appended, skipped = seed_given(store, given)
    except Moved as moved:
        print(f"seed: {moved}", file=sys.stderr)
        return 1
    finally:
        store.close()
    print(f"seed: {appended} event(s) appended to {location}, {skipped} already there")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, sqlite3.Error) as failure:
        print(f"seed: {failure}", file=sys.stderr)
        sys.exit(1)
