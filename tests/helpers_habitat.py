"""Habitat and partnership test seeds."""

from __future__ import annotations

from datetime import date

from helpers_seed import make_person
from rookery.camera_traps import CameraTrap, deploy_trap
from rookery.grounds_zones import GroundsZone, create_zone
from rookery.invasive_control import InvasiveCase, record_treatment
from rookery.store import Store
from rookery.tree_surveys import TreeSurvey, record_tree_survey
from rookery.water_tests import WaterTest, record_water_test


def make_zone(store: Store, **overrides: object) -> GroundsZone:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "North Pond",
        "kind": "pond",
        "area_sqm": 2400,
    }
    values.update(overrides)
    return create_zone(store, **values)  # type: ignore[arg-type]


def make_water_test(store: Store, **overrides: object) -> WaterTest:
    if not store.connection.execute(
        "SELECT 1 FROM grounds_zones WHERE slug = 'north-pond'"
    ).fetchone():
        make_zone(store)
    if not store.connection.execute("SELECT 1 FROM people WHERE slug = 'vera-vet'").fetchone():
        make_person(store)
    values: dict[str, object] = {
        "actor": "ada",
        "zone_slug": "north-pond",
        "tested_on": date(2026, 6, 1),
        "ph_milli": 7200,
        "dissolved_oxygen_milli": 8200,
        "ammonia_milli": 120,
        "temperature_milli_c": 17400,
        "tested_by_slug": "vera-vet",
    }
    values.update(overrides)
    return record_water_test(store, **values)  # type: ignore[arg-type]


def make_tree_survey(store: Store, **overrides: object) -> TreeSurvey:
    if not store.connection.execute(
        "SELECT 1 FROM grounds_zones WHERE slug = 'west-wood'"
    ).fetchone():
        make_zone(store, name="West Wood", kind="woodland", area_sqm=18000)
    if not store.connection.execute("SELECT 1 FROM people WHERE slug = 'vera-vet'").fetchone():
        make_person(store)
    values: dict[str, object] = {
        "actor": "ada",
        "zone_slug": "west-wood",
        "surveyed_on": date(2026, 3, 1),
        "surveyor_slug": "vera-vet",
        "tree_count": 420,
        "dead_count": 6,
        "condition": "healthy",
        "next_due_on": date(2027, 3, 1),
    }
    values.update(overrides)
    return record_tree_survey(store, **values)  # type: ignore[arg-type]


def make_invasive_case(store: Store, **overrides: object) -> InvasiveCase:
    if not store.connection.execute(
        "SELECT 1 FROM grounds_zones WHERE slug = 'north-pond'"
    ).fetchone():
        make_zone(store)
    values: dict[str, object] = {
        "actor": "ada",
        "zone_slug": "north-pond",
        "species_name": "Himalayan balsam",
        "method": "pulling",
        "treated_on": date(2026, 6, 1),
        "area_sqm": 300,
        "follow_up_due_on": date(2026, 7, 1),
    }
    values.update(overrides)
    return record_treatment(store, **values)  # type: ignore[arg-type]


def make_trap(store: Store, **overrides: object) -> CameraTrap:
    if not store.connection.execute(
        "SELECT 1 FROM grounds_zones WHERE slug = 'north-pond'"
    ).fetchone():
        make_zone(store)
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Pond Cam One",
        "zone_slug": "north-pond",
        "deployed_on": date(2026, 6, 1),
        "battery_percent": 90,
    }
    values.update(overrides)
    return deploy_trap(store, **values)  # type: ignore[arg-type]
