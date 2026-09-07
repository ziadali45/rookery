"""File-drop channels: declared inboxes with format and size rules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import require_choice, require_positive_int

CHANNEL_KINDS = ("lab-results", "bank-feed", "partner-export", "sensor", "other")
CHANNEL_FORMATS = ("csv", "json", "xml", "pdf")
CHANNEL_STATUSES = ("active", "paused", "retired")
_TRANSITIONS: dict[str, frozenset[str]] = {
    "active": frozenset({"paused", "retired"}),
    "paused": frozenset({"active", "retired"}),
    "retired": frozenset(),
}


@dataclass(frozen=True)
class DropChannel(DictRecord):
    id: int
    slug: str
    name: str
    kind: str
    expected_format: str
    max_bytes: int
    status: str
    notes: str
    created_at: str
    updated_at: str


CHANNELS = SlugEntity("drop_channels", "drop channel", "drop_channel", DropChannel)


def create_channel(
    store: Store,
    *,
    actor: str,
    name: str,
    kind: str,
    expected_format: str,
    max_bytes: int,
    notes: str = "",
    now: datetime | None = None,
) -> DropChannel:
    require_choice(kind, CHANNEL_KINDS, field="kind")
    require_choice(expected_format, CHANNEL_FORMATS, field="expected_format")
    require_positive_int(max_bytes, field="max_bytes")
    return CHANNELS.create_named(
        store,
        actor=actor,
        name=name,
        values={
            "kind": kind,
            "expected_format": expected_format,
            "max_bytes": max_bytes,
            "status": "active",
            "notes": notes.strip(),
        },
        now=now,
    )


def get_channel(store: Store, slug: str) -> DropChannel:
    return CHANNELS.get(store, slug)


def list_channels(
    store: Store, *, status: str | None = None, kind: str | None = None
) -> list[DropChannel]:
    return CHANNELS.list_filtered(store, status=status, kind=kind)


def change_channel_status(
    store: Store,
    *,
    actor: str,
    slug: str,
    new_status: str,
    now: datetime | None = None,
) -> DropChannel:
    return CHANNELS.transition(
        store,
        actor=actor,
        slug=slug,
        new_status=new_status,
        statuses=CHANNEL_STATUSES,
        allowed=_TRANSITIONS,
        now=now,
    )
