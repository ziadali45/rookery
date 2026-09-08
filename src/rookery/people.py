"""People: staff and volunteers, their roles, and their qualifications.

A qualification is a dated credential, not a permanent flag: it is only
valid between its issue and expiry dates, and ``is_qualified_on`` derives
that from the stored dates every time. An expired qualification never
silently counts as valid, which is what medication and handling rules
will rely on. People who have left keep their record (and their
qualification history) but cannot be granted new qualifications.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timezone

from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StateTransitionError
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    require_actor,
    require_choice,
    require_email,
    require_name,
    slugify,
)

ROLES = ("keeper", "vet", "vet-nurse", "volunteer", "coordinator")
PERSON_STATUSES = ("active", "on-leave", "left")
QUALIFICATION_KINDS = (
    "medication",
    "anaesthesia",
    "handling-raptors",
    "handling-mammals",
    "first-aid",
)

_ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "active": frozenset({"on-leave", "left"}),
    "on-leave": frozenset({"active", "left"}),
    "left": frozenset(),
}


@dataclass(frozen=True)
class Person:
    id: int
    slug: str
    name: str
    email: str
    role: str
    status: str
    joined_on: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "slug": self.slug,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "status": self.status,
            "joined_on": self.joined_on,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True)
class Qualification:
    id: int
    person_slug: str
    kind: str
    issued_on: str
    expires_on: str
    created_at: str

    def is_valid_on(self, day: date) -> bool:
        """Valid on the issue day and the expiry day, not outside them."""
        return date.fromisoformat(self.issued_on) <= day <= date.fromisoformat(self.expires_on)

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "person_slug": self.person_slug,
            "kind": self.kind,
            "issued_on": self.issued_on,
            "expires_on": self.expires_on,
            "created_at": self.created_at,
        }


def _person_from_row(row: sqlite3.Row) -> Person:
    return Person(
        id=int(row["id"]),
        slug=str(row["slug"]),
        name=str(row["name"]),
        email=str(row["email"]),
        role=str(row["role"]),
        status=str(row["status"]),
        joined_on=str(row["joined_on"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def _qualification_from_row(row: sqlite3.Row) -> Qualification:
    return Qualification(
        id=int(row["id"]),
        person_slug=str(row["person_slug"]),
        kind=str(row["kind"]),
        issued_on=str(row["issued_on"]),
        expires_on=str(row["expires_on"]),
        created_at=str(row["created_at"]),
    )


def add_person(
    store: Store,
    *,
    actor: str,
    name: str,
    email: str,
    role: str,
    joined_on: date,
    now: datetime | None = None,
) -> Person:
    actor = require_actor(actor)
    name = require_name(name)
    email = require_email(email)
    require_choice(role, ROLES, field="role")
    slug = slugify(name)
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        clash = conn.execute(
            "SELECT slug, email FROM people WHERE slug = ? OR email = ?",
            (slug, email),
        ).fetchone()
        if clash is not None:
            if str(clash["slug"]) == slug:
                raise ConflictError(f"person already exists: {slug}")
            raise ConflictError(f"email already registered: {email}")
        conn.execute(
            "INSERT INTO people"
            " (slug, name, email, role, status, joined_on, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, 'active', ?, ?, ?)",
            (slug, name, email, role, joined_on.isoformat(), stamp, stamp),
        )
        store.audit(
            actor=actor,
            action="add",
            entity="person",
            entity_id=slug,
            detail=f"role={role}",
            now=now,
        )
    return get_person(store, slug)


def get_person(store: Store, slug: str) -> Person:
    row = store.connection.execute("SELECT * FROM people WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such person: {slug}")
    return _person_from_row(row)


def list_people(
    store: Store, *, role: str | None = None, status: str | None = None
) -> list[Person]:
    if role is not None:
        require_choice(role, ROLES, field="role")
    if status is not None:
        require_choice(status, PERSON_STATUSES, field="status")
    rows = store.connection.execute(
        "SELECT * FROM people"
        " WHERE (? IS NULL OR role = ?)"
        " AND (? IS NULL OR status = ?)"
        " ORDER BY name, id",
        (role, role, status, status),
    ).fetchall()
    return [_person_from_row(row) for row in rows]


def change_person_status(
    store: Store,
    *,
    actor: str,
    slug: str,
    new_status: str,
    now: datetime | None = None,
) -> Person:
    actor = require_actor(actor)
    require_choice(new_status, PERSON_STATUSES, field="status")
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        row = conn.execute("SELECT status FROM people WHERE slug = ?", (slug,)).fetchone()
        if row is None:
            raise NotFoundError(f"no such person: {slug}")
        current = str(row["status"])
        if new_status == current:
            raise StateTransitionError(f"person {slug} is already {new_status}")
        if new_status not in _ALLOWED_TRANSITIONS[current]:
            raise StateTransitionError(f"person {slug} cannot move from {current} to {new_status}")
        conn.execute(
            "UPDATE people SET status = ?, updated_at = ? WHERE slug = ?",
            (new_status, stamp, slug),
        )
        store.audit(
            actor=actor,
            action=f"status:{new_status}",
            entity="person",
            entity_id=slug,
            detail=f"{current} -> {new_status}",
            now=now,
        )
    return get_person(store, slug)


def grant_qualification(
    store: Store,
    *,
    actor: str,
    person_slug: str,
    kind: str,
    issued_on: date,
    expires_on: date,
    now: datetime | None = None,
) -> Qualification:
    actor = require_actor(actor)
    require_choice(kind, QUALIFICATION_KINDS, field="kind")
    if expires_on <= issued_on:
        raise InvalidInputError(f"expires_on must be after issued_on: {issued_on} to {expires_on}")
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        person = conn.execute(
            "SELECT id, status FROM people WHERE slug = ?", (person_slug,)
        ).fetchone()
        if person is None:
            raise NotFoundError(f"no such person: {person_slug}")
        if str(person["status"]) == "left":
            raise ConflictError(f"person has left and cannot be qualified: {person_slug}")
        duplicate = conn.execute(
            "SELECT id FROM qualifications WHERE person_id = ? AND kind = ? AND issued_on = ?",
            (int(person["id"]), kind, issued_on.isoformat()),
        ).fetchone()
        if duplicate is not None:
            raise ConflictError(
                f"qualification already recorded: {person_slug} {kind} issued {issued_on}"
            )
        cursor = conn.execute(
            "INSERT INTO qualifications (person_id, kind, issued_on, expires_on, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (int(person["id"]), kind, issued_on.isoformat(), expires_on.isoformat(), stamp),
        )
        qualification_id = int(cursor.lastrowid or 0)
        store.audit(
            actor=actor,
            action="qualify",
            entity="person",
            entity_id=person_slug,
            detail=f"{kind} {issued_on} to {expires_on}",
            now=now,
        )
    row = store.connection.execute(
        "SELECT qualifications.*, people.slug AS person_slug FROM qualifications"
        " JOIN people ON people.id = qualifications.person_id WHERE qualifications.id = ?",
        (qualification_id,),
    ).fetchone()
    return _qualification_from_row(row)


def list_qualifications(store: Store, person_slug: str) -> list[Qualification]:
    get_person(store, person_slug)
    rows = store.connection.execute(
        "SELECT qualifications.*, people.slug AS person_slug FROM qualifications"
        " JOIN people ON people.id = qualifications.person_id"
        " WHERE people.slug = ? ORDER BY qualifications.kind, qualifications.issued_on",
        (person_slug,),
    ).fetchall()
    return [_qualification_from_row(row) for row in rows]


def is_qualified_on(store: Store, person_slug: str, kind: str, day: date) -> bool:
    """Whether an active person holds ``kind`` valid on ``day``.

    Derived from stored dates on every call: someone on leave or who has
    left is not qualified for duty, and an expired credential never
    counts, however recently it lapsed.
    """
    require_choice(kind, QUALIFICATION_KINDS, field="kind")
    person = get_person(store, person_slug)
    if person.status != "active":
        return False
    row = store.connection.execute(
        "SELECT COUNT(*) AS total FROM qualifications"
        " JOIN people ON people.id = qualifications.person_id"
        " WHERE people.slug = ? AND qualifications.kind = ?"
        " AND qualifications.issued_on <= ? AND qualifications.expires_on >= ?",
        (person_slug, kind, day.isoformat(), day.isoformat()),
    ).fetchone()
    return int(row["total"]) > 0
