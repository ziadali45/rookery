"""Species profiles: the care requirements every patient inherits.

A species record is reference data the centre maintains once — diet,
habitat, size class, whether the animal is solitary or legally
protected, and the minimum weight at which release may be considered.
Patients point at a species; housing and release rules read from here.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from rookery.errors import ConflictError, NotFoundError
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    require_actor,
    require_choice,
    require_name,
    require_positive_int,
    slugify,
)

DIET_CLASSES = ("carnivore", "herbivore", "omnivore", "insectivore", "piscivore")
HABITATS = ("aviary", "pond", "woodland", "grassland", "burrow", "terrarium", "indoor")
SIZE_CLASSES = ("tiny", "small", "medium", "large")

# Diet classes that hunt other patients if housed with them.
PREDATOR_DIETS = frozenset({"carnivore", "piscivore"})

# Enclosure capacity a patient of each size class occupies. One home for
# this table: housing rules and occupancy reports both read it.
SIZE_CLASS_UNITS = {"tiny": 1, "small": 2, "medium": 4, "large": 8}


@dataclass(frozen=True)
class Species:
    id: int
    slug: str
    name: str
    scientific_name: str
    diet_class: str
    habitat: str
    size_class: str
    protected: bool
    solitary: bool
    release_min_weight_g: int | None
    created_at: str
    archived_at: str | None

    @property
    def is_predator(self) -> bool:
        return self.diet_class in PREDATOR_DIETS

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "slug": self.slug,
            "name": self.name,
            "scientific_name": self.scientific_name,
            "diet_class": self.diet_class,
            "habitat": self.habitat,
            "size_class": self.size_class,
            "protected": self.protected,
            "solitary": self.solitary,
            "release_min_weight_g": self.release_min_weight_g,
            "created_at": self.created_at,
            "archived_at": self.archived_at,
        }


def _from_row(row: sqlite3.Row) -> Species:
    return Species(
        id=int(row["id"]),
        slug=str(row["slug"]),
        name=str(row["name"]),
        scientific_name=str(row["scientific_name"]),
        diet_class=str(row["diet_class"]),
        habitat=str(row["habitat"]),
        size_class=str(row["size_class"]),
        protected=bool(row["protected"]),
        solitary=bool(row["solitary"]),
        release_min_weight_g=(
            int(row["release_min_weight_g"]) if row["release_min_weight_g"] is not None else None
        ),
        created_at=str(row["created_at"]),
        archived_at=str(row["archived_at"]) if row["archived_at"] is not None else None,
    )


def create_species(
    store: Store,
    *,
    actor: str,
    name: str,
    diet_class: str,
    habitat: str,
    size_class: str,
    scientific_name: str = "",
    protected: bool = False,
    solitary: bool = False,
    release_min_weight_g: int | None = None,
    now: datetime | None = None,
) -> Species:
    actor = require_actor(actor)
    name = require_name(name)
    require_choice(diet_class, DIET_CLASSES, field="diet_class")
    require_choice(habitat, HABITATS, field="habitat")
    require_choice(size_class, SIZE_CLASSES, field="size_class")
    if release_min_weight_g is not None:
        require_positive_int(release_min_weight_g, field="release_min_weight_g")
    slug = slugify(name)
    moment = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        existing = conn.execute("SELECT id FROM species WHERE slug = ?", (slug,)).fetchone()
        if existing is not None:
            raise ConflictError(f"species already exists: {slug}")
        conn.execute(
            "INSERT INTO species (slug, name, scientific_name, diet_class, habitat,"
            " size_class, protected, solitary, release_min_weight_g, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                slug,
                name,
                scientific_name.strip(),
                diet_class,
                habitat,
                size_class,
                int(protected),
                int(solitary),
                release_min_weight_g,
                moment,
            ),
        )
        store.audit(actor=actor, action="create", entity="species", entity_id=slug, now=now)
    return get_species(store, slug, include_archived=True)


def get_species(store: Store, slug: str, *, include_archived: bool = False) -> Species:
    row = store.connection.execute("SELECT * FROM species WHERE slug = ?", (slug,)).fetchone()
    if row is None or (row["archived_at"] is not None and not include_archived):
        raise NotFoundError(f"no such species: {slug}")
    return _from_row(row)


def list_species(
    store: Store, *, habitat: str | None = None, include_archived: bool = False
) -> list[Species]:
    if habitat is not None:
        require_choice(habitat, HABITATS, field="habitat")
    rows = store.connection.execute(
        "SELECT * FROM species"
        " WHERE (? IS NULL OR habitat = ?)"
        " AND (? = 1 OR archived_at IS NULL)"
        " ORDER BY name, id",
        (habitat, habitat, int(include_archived)),
    ).fetchall()
    return [_from_row(row) for row in rows]


def archive_species(store: Store, *, actor: str, slug: str, now: datetime | None = None) -> Species:
    actor = require_actor(actor)
    moment = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        row = conn.execute("SELECT archived_at FROM species WHERE slug = ?", (slug,)).fetchone()
        if row is None:
            raise NotFoundError(f"no such species: {slug}")
        if row["archived_at"] is not None:
            raise ConflictError(f"species is already archived: {slug}")
        conn.execute("UPDATE species SET archived_at = ? WHERE slug = ?", (moment, slug))
        store.audit(actor=actor, action="archive", entity="species", entity_id=slug, now=now)
    return get_species(store, slug, include_archived=True)
