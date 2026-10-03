"""Domain seed helpers: species, enclosures, patients, people, stock."""

from __future__ import annotations

from datetime import date, datetime, timezone

from rookery.enclosures import Enclosure, create_enclosure
from rookery.patients import Patient, admit_patient
from rookery.people import Person, Qualification, add_person, grant_qualification
from rookery.species import Species, create_species
from rookery.stock_batches import StockBatch, receive_batch
from rookery.stock_items import StockItem, create_stock_item
from rookery.store import Store


def make_species(
    store: Store,
    *,
    name: str = "Red kite",
    diet_class: str = "carnivore",
    habitat: str = "aviary",
    size_class: str = "large",
    actor: str = "ada",
    solitary: bool = False,
    protected: bool = False,
    release_min_weight_g: int | None = None,
) -> Species:
    return create_species(
        store,
        actor=actor,
        name=name,
        diet_class=diet_class,
        habitat=habitat,
        size_class=size_class,
        solitary=solitary,
        protected=protected,
        release_min_weight_g=release_min_weight_g,
    )


def make_enclosure(
    store: Store,
    *,
    name: str = "North Aviary",
    habitat: str = "aviary",
    capacity_units: int = 8,
    actor: str = "ada",
) -> Enclosure:
    return create_enclosure(
        store, actor=actor, name=name, habitat=habitat, capacity_units=capacity_units
    )


def make_patient(
    store: Store,
    *,
    code: str = "kite-001",
    species_slug: str = "red-kite",
    name: str = "Kite patient",
    actor: str = "ada",
    enclosure_slug: str | None = None,
    quarantined: bool = False,
    weight_g: int | None = None,
    admitted_at: datetime | None = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc),
    admission_cause: str = "unknown",
) -> Patient:
    return admit_patient(
        store,
        actor=actor,
        code=code,
        species_slug=species_slug,
        name=name,
        enclosure_slug=enclosure_slug,
        quarantined=quarantined,
        weight_g=weight_g,
        admitted_at=admitted_at,
        admission_cause=admission_cause,
    )


def seed_kite_and_aviary(store: Store) -> None:
    make_species(store)
    make_enclosure(store)


def make_person(
    store: Store,
    *,
    name: str = "Vera Vet",
    email: str = "vera@example.org",
    role: str = "vet",
    joined_on: date = date(2026, 1, 5),
    actor: str = "ada",
) -> Person:
    return add_person(store, actor=actor, name=name, email=email, role=role, joined_on=joined_on)


def qualify_person(
    store: Store,
    *,
    person_slug: str = "vera-vet",
    kind: str = "medication",
    issued_on: date = date(2026, 2, 1),
    expires_on: date = date(2027, 2, 1),
    actor: str = "ada",
) -> Qualification:
    return grant_qualification(
        store,
        actor=actor,
        person_slug=person_slug,
        kind=kind,
        issued_on=issued_on,
        expires_on=expires_on,
    )


def make_stock_item(
    store: Store,
    *,
    name: str = "Meloxicam",
    kind: str = "medicine",
    unit: str = "millilitre",
    reorder_threshold_milli: int = 0,
    actor: str = "ada",
) -> StockItem:
    return create_stock_item(
        store,
        actor=actor,
        name=name,
        kind=kind,
        unit=unit,
        reorder_threshold_milli=reorder_threshold_milli,
    )


def receive_stock(
    store: Store,
    *,
    item_slug: str = "meloxicam",
    lot_code: str = "lot-a",
    quantity_milli: int = 10_000,
    received_on: date = date(2026, 12, 1),
    expiry_on: date = date(2027, 6, 1),
    unit_cost_cents: int = 250,
    actor: str = "ada",
) -> StockBatch:
    return receive_batch(
        store,
        actor=actor,
        item_slug=item_slug,
        lot_code=lot_code,
        quantity_milli=quantity_milli,
        received_on=received_on,
        expiry_on=expiry_on,
        unit_cost_cents=unit_cost_cents,
    )
