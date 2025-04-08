"""Which species a permit covers, with optional individual caps."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, NotFoundError
from rookery.permits import PERMITS
from rookery.records import DictRecord, list_records
from rookery.species import get_species
from rookery.store import Store, insert_row
from rookery.validation import require_actor, require_positive_int, stamp_now


@dataclass(frozen=True)
class PermitCoverage(DictRecord):
    id: int
    permit_slug: str
    species_slug: str
    species_name: str
    protected: bool
    max_individuals: int | None
    created_at: str


_SELECT = (
    "SELECT permit_species.id, permits.slug AS permit_slug,"
    " species.slug AS species_slug, species.name AS species_name,"
    " species.protected, permit_species.max_individuals,"
    " permit_species.created_at FROM permit_species"
    " JOIN permits ON permits.id = permit_species.permit_id"
    " JOIN species ON species.id = permit_species.species_id"
)


def cover_species(
    store: Store,
    *,
    actor: str,
    permit_slug: str,
    species_slug: str,
    max_individuals: int | None = None,
    now: datetime | None = None,
) -> PermitCoverage:
    actor = require_actor(actor)
    if max_individuals is not None:
        require_positive_int(max_individuals, field="max_individuals")
    species = get_species(store, species_slug)
    with store.transaction() as conn:
        permit_id = PERMITS.require_id(conn, permit_slug)
        existing = conn.execute(
            "SELECT id FROM permit_species WHERE permit_id = ? AND species_id = ?",
            (permit_id, species.id),
        ).fetchone()
        if existing is not None:
            raise ConflictError(f"permit {permit_slug} already covers {species_slug}")
        insert_row(
            conn,
            "permit_species",
            {
                "permit_id": permit_id,
                "species_id": species.id,
                "max_individuals": max_individuals,
                "created_at": stamp_now(now),
            },
        )
        store.audit(actor, "cover", "permit", permit_slug, species_slug, now)
    return list_coverage(store, permit_slug=permit_slug)[-1]


def uncover_species(
    store: Store,
    *,
    actor: str,
    permit_slug: str,
    species_slug: str,
    now: datetime | None = None,
) -> None:
    actor = require_actor(actor)
    species = get_species(store, species_slug, include_archived=True)
    with store.transaction() as conn:
        permit_id = PERMITS.require_id(conn, permit_slug)
        cursor = conn.execute(
            "DELETE FROM permit_species WHERE permit_id = ? AND species_id = ?",
            (permit_id, species.id),
        )
        if cursor.rowcount == 0:
            raise NotFoundError(f"permit {permit_slug} does not cover {species_slug}")
        store.audit(actor, "uncover", "permit", permit_slug, species_slug, now)


def list_coverage(
    store: Store, *, permit_slug: str | None = None, species_slug: str | None = None
) -> list[PermitCoverage]:
    return list_records(
        store.connection,
        PermitCoverage,
        f"{_SELECT} WHERE (? IS NULL OR permits.slug = ?)"
        " AND (? IS NULL OR species.slug = ?)"
        " ORDER BY permits.slug, species.name, permit_species.id",
        (permit_slug, permit_slug, species_slug, species_slug),
    )
