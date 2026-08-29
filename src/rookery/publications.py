"""Publications log: manuscripts from draft to published."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.records import DictRecord, fetch_record, list_records
from rookery.research_projects import PROJECTS
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.transitions import require_transition
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    slugify,
    stamp_now,
)

PUBLICATION_STATUSES = ("draft", "submitted", "accepted", "published")
_ALLOWED: dict[str, frozenset[str]] = {
    "draft": frozenset({"submitted"}),
    "submitted": frozenset({"accepted", "draft"}),
    "accepted": frozenset({"published"}),
    "published": frozenset(),
}


@dataclass(frozen=True)
class Publication(DictRecord):
    id: int
    slug: str
    title: str
    project_slug: str | None
    authors: str
    venue: str
    published_on: str | None
    doi: str
    status: str
    created_at: str


PUBLICATIONS = SlugEntity(
    table="publications",
    label="publication",
    entity="publication",
    record_type=Publication,
)
_SELECT = (
    "SELECT publications.id, publications.slug, publications.title,"
    " research_projects.slug AS project_slug, publications.authors,"
    " publications.venue, publications.published_on, publications.doi,"
    " publications.status, publications.created_at FROM publications"
    " LEFT JOIN research_projects ON research_projects.id = publications.project_id"
)


def add_publication(
    store: Store,
    *,
    actor: str,
    title: str,
    authors: str,
    project_slug: str | None = None,
    venue: str = "",
    doi: str = "",
    now: datetime | None = None,
) -> Publication:
    actor = require_actor(actor)
    title = require_name(title, field="title")
    authors = require_name(authors, field="authors")
    slug = slugify(title)

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        project_id = PROJECTS.require_id(conn, project_slug) if project_slug else None
        return {"project_id": project_id}

    PUBLICATIONS.create_row(
        store,
        actor=actor,
        slug=slug,
        values={
            "slug": slug,
            "title": title,
            "authors": authors,
            "venue": venue.strip(),
            "doi": doi.strip(),
            "status": "draft",
        },
        now=now,
        check=check,
    )
    return get_publication(store, slug)


def get_publication(store: Store, slug: str) -> Publication:
    return fetch_record(
        store.connection,
        Publication,
        f"{_SELECT} WHERE publications.slug = ?",
        (slug,),
        label="publication",
        key=slug,
    )


def list_publications(
    store: Store, *, status: str | None = None, project_slug: str | None = None
) -> list[Publication]:
    if status is not None:
        require_choice(status, PUBLICATION_STATUSES, field="status")
    return list_records(
        store.connection,
        Publication,
        f"{_SELECT} WHERE (? IS NULL OR publications.status = ?)"
        " AND (? IS NULL OR research_projects.slug = ?)"
        " ORDER BY publications.title, publications.id",
        (status, status, project_slug, project_slug),
    )


@dataclass(frozen=True)
class PublicationSummaryRow(DictRecord):
    status: str
    publications: int


def publication_summary(store: Store) -> list[PublicationSummaryRow]:
    return list_records(
        store.connection,
        PublicationSummaryRow,
        "SELECT status, COUNT(*) AS publications FROM publications GROUP BY status ORDER BY status",
    )


def change_publication_status(
    store: Store,
    *,
    actor: str,
    slug: str,
    new_status: str,
    published_on: date | None = None,
    now: datetime | None = None,
) -> Publication:
    if new_status == "published" and published_on is None:
        raise InvalidInputError("published_on is required when publishing")
    if new_status != "published" and published_on is not None:
        raise InvalidInputError("published_on only applies when publishing")

    actor = require_actor(actor)
    require_choice(new_status, PUBLICATION_STATUSES, field="status")
    with store.transaction() as conn:
        row = PUBLICATIONS.require_row(conn, slug)
        require_transition(
            label="publication",
            key=slug,
            current=str(row["status"]),
            new_status=new_status,
            allowed=_ALLOWED,
        )
        conn.execute(
            "UPDATE publications SET status = ?, published_on = ?, updated_at = ? WHERE slug = ?",
            (
                new_status,
                published_on.isoformat() if published_on else row["published_on"],
                stamp_now(now),
                slug,
            ),
        )
        store.audit(actor, f"status:{new_status}", "publication", slug, "", now)
    return get_publication(store, slug)
