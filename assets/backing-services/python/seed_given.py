"""What a seed door does with a story's givens, written against the event-store port.

Each durable store's door (`scripts/seed.py` on Postgres, `scripts/seed_sqlite.py` on SQLite) opens
its own store and hands it here, so the rules below are one spelling and not one per store: a given
is checked before anything is written, goes in at its stream's current version as a system actor's
event, and **a replay records nothing twice** — an event's identity is the hash of its stream, its
type and its data, and one already on the stream with the same hash is skipped.

Beside the doors rather than inside the service's package, for the reason they are: application
code must never be able to import a door.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from delivery_starter.application.ports.events import (
    Actor,
    Appended,
    DomainEvent,
    EventStore,
    create_correlation_id,
    current_version,
)

#: Who the log says wrote a seeded event: no person did, and the log should not pretend one had.
SEED_ACTOR_KIND, SEED_ACTOR_ID = "system", "seed-door"


class Moved(Exception):
    """A stream moved while the door appended to it: running the door again is the remedy."""


def identity(stream: str, event_type: str, data: Mapping[str, object]) -> str:
    """The same event given twice has the same identity, whatever order its keys are in."""
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{stream}\0{event_type}\0{canonical}".encode()).hexdigest()


def read_given(path: str) -> list[dict[str, Any]]:
    """The file's events, each checked for the three fields the door needs, before any write."""
    parsed = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(parsed, list):
        raise ValueError(f"{path} is a list of {{stream, event, data}}")
    given = []
    for number, one in enumerate(parsed, start=1):
        if not isinstance(one, dict):
            raise ValueError(f"given {number} is not an object")
        if not isinstance(one.get("stream"), str) or not one["stream"].strip():
            raise ValueError(f"given {number} names no stream")
        if not isinstance(one.get("event"), str) or not one["event"].strip():
            raise ValueError(f"given {number} names no event")
        if not isinstance(one.get("data"), dict):
            raise ValueError(f"given {number}'s data is an object in the model's shape")
        given.append(one)
    return given


def seed_given(store: EventStore, given: list[dict[str, Any]]) -> tuple[int, int]:
    """Append each given not already on its stream, in order, under one correlation id for the run.

    Returns how many were appended and how many were already there. Raises `Moved` where a stream
    moved under the door, which is what a second writer — the running app — can do.
    """
    correlation = create_correlation_id(uuid.uuid4())
    appended = skipped = 0
    for one in given:
        existing = store.read(one["stream"])
        seen = {identity(event.stream_id, event.type, event.payload) for event in existing}
        if identity(one["stream"], one["event"], one["data"]) in seen:
            skipped += 1
            continue
        event = DomainEvent(
            type=one["event"],
            schema_version=1,
            stream_id=one["stream"],
            payload=one["data"],
            occurred_at=datetime.now(UTC).isoformat(),
            actor=Actor(kind=SEED_ACTOR_KIND, id=SEED_ACTOR_ID),
            correlation_id=correlation,
        )
        result = store.append(one["stream"], current_version(existing), [event])
        if not isinstance(result, Appended):
            raise Moved(
                f"{one['event']} on {one['stream']} was not appended: the stream moved to version "
                f"{result.actual_version} while this ran. Run it again."
            )
        appended += 1
    return appended, skipped
