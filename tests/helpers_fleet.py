"""Fleet, equipment, and safety test seeds."""

from __future__ import annotations

from datetime import date

from helpers_seed import make_person, make_stock_item, qualify_person
from rookery.coshh import CoshhSubstance, create_substance
from rookery.equipment import Equipment, create_equipment
from rookery.risk import RiskAssessment, create_risk_assessment
from rookery.store import Store
from rookery.vehicles import Vehicle, create_vehicle


def make_vehicle(store: Store, **overrides: object) -> Vehicle:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Rescue Van",
        "registration": "AB12 CDE",
        "kind": "van",
        "acquired_on": date(2025, 1, 10),
        "service_due_on": date(2026, 6, 1),
        "mot_due_on": date(2026, 7, 1),
        "insurance_due_on": date(2026, 8, 1),
        "odometer_km": 42000,
    }
    values.update(overrides)
    return create_vehicle(store, **values)  # type: ignore[arg-type]


def make_driver(store: Store, *, slug_name: str = "Kim Keeper") -> str:
    person = make_person(
        store, name=slug_name, email=f"{slug_name.split()[0].lower()}@example.org", role="keeper"
    )
    qualify_person(
        store,
        person_slug=person.slug,
        kind="driving",
        issued_on=date(2025, 6, 1),
        expires_on=date(2028, 6, 1),
    )
    return person.slug


def make_equipment(store: Store, **overrides: object) -> Equipment:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Incubator One",
        "category": "medical",
        "acquired_on": date(2025, 3, 1),
        "location": "clinic",
        "calibration_due_on": date(2026, 6, 1),
        "test_due_on": date(2026, 9, 1),
        "replacement_cents": 120000,
    }
    values.update(overrides)
    return create_equipment(store, **values)  # type: ignore[arg-type]


def make_risk(store: Store, **overrides: object) -> RiskAssessment:
    if not store.connection.execute("SELECT 1 FROM people WHERE slug = 'kim-keeper'").fetchone():
        make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")
    values: dict[str, object] = {
        "actor": "ada",
        "title": "Raptor Handling",
        "area": "aviary",
        "assessor_slug": "kim-keeper",
        "assessed_on": date(2026, 1, 15),
        "review_due_on": date(2026, 7, 15),
        "likelihood": 3,
        "severity": 4,
        "hazards": "talons",
        "controls": "gloves",
    }
    values.update(overrides)
    return create_risk_assessment(store, **values)  # type: ignore[arg-type]


def make_coshh(store: Store, **overrides: object) -> CoshhSubstance:
    if not store.connection.execute(
        "SELECT 1 FROM stock_items WHERE slug = 'disinfectant'"
    ).fetchone():
        make_stock_item(store, name="Disinfectant", kind="consumable", unit="millilitre")
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Disinfectant Concentrate",
        "hazard_class": "corrosive",
        "storage_location": "chemical store",
        "assessed_on": date(2026, 1, 15),
        "review_due_on": date(2027, 1, 15),
        "stock_item_slug": "disinfectant",
        "safety_data_sheet": "sds/disinfectant.pdf",
    }
    values.update(overrides)
    return create_substance(store, **values)  # type: ignore[arg-type]
