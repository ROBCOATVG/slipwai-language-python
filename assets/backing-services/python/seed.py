#!/usr/bin/env python3
"""The seed door: append the events a slice's `try-it.json` *gives*, through the store port.

    make seed-<service> FILE=<json>

The file is a list of `{"stream", "event", "data"}`: the events a story needs that the slice
which would have written them has not been built yet — a view seeded to a state, so a person can
judge it before its producers exist. They go in the way every event goes in: through this
service's event-store port, at the stream's current version, each attributed to a system actor
and to one correlation id for the run. Never through an HTTP route — this is a process with the
store's credentials, and the app serves no door.

**A replay records nothing twice**: `scripts/seed_given.py` says how, for every store's door.
**It needs the durable store**: with no `DATABASE_URL` there is no log to append to, and this
says so and exits 2, rather than seeding an in-memory store the next process would never see.

A plain script beside the service rather than a module inside its package, for the reason
`migrations/apply.py` is: application code must never be able to import the door.
"""

from __future__ import annotations

import os
import sys

from seed_given import Moved, read_given, seed_given

NO_DATABASE = (
    "seed: DATABASE_URL is unset, so there is no durable store to append to. The seed door "
    "needs the database `make services-up` starts; an in-memory store would be gone before "
    "the app read it."
)


def main(arguments: list[str]) -> int:
    if not arguments:
        print(
            "seed: give the file of events to append — make seed-<service> FILE=<json>",
            file=sys.stderr,
        )
        return 1
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        print(NO_DATABASE, file=sys.stderr)
        return 2
    given = read_given(arguments[0])

    # Imported after the checks above, so a missing file or an unset URL is reported without the
    # driver — and the package is importable only from the environment the gate built.
    import psycopg

    from delivery_starter.adapters.driven.event_store_postgres import create_postgres_event_store

    with psycopg.connect(url) as connection:
        try:
            appended, skipped = seed_given(create_postgres_event_store(connection), given)
        except Moved as moved:
            print(f"seed: {moved}", file=sys.stderr)
            return 1
    print(f"seed: {appended} event(s) appended, {skipped} already there")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as failure:
        print(f"seed: {failure}", file=sys.stderr)
        sys.exit(1)
