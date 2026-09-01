from datetime import timedelta

import pytest

from helpers import make_person
from rookery.errors import ConflictError, InvalidInputError
from rookery.intake import get_intake_report
from rookery.store import Store
from rookery.transports import assign_transport
from test_intake import FOUND, NOW, make_report


def seed_driver(store: Store) -> None:
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")


def test_assign_transport_moves_report_to_transporting(store: Store) -> None:
    seed_driver(store)
    make_report(store)
    transport = assign_transport(
        store,
        actor="ada",
        code="trip-001",
        intake_code="intake-001",
        person_slug="kim-keeper",
        pickup_at=FOUND + timedelta(hours=1),
        vehicle="van 2",
        now=NOW,
    )
    assert transport.status == "assigned"
    assert transport.person_slug == "kim-keeper"
    assert get_intake_report(store, "intake-001").status == "transporting"


def test_assign_transport_refuses_overlap_and_early_pickup(store: Store) -> None:
    seed_driver(store)
    make_report(store)
    make_report(store, code="intake-002")
    assign_transport(
        store,
        actor="ada",
        code="trip-001",
        intake_code="intake-001",
        person_slug="kim-keeper",
        pickup_at=FOUND + timedelta(hours=1),
        now=NOW,
    )
    with pytest.raises(ConflictError, match="already has transport"):
        assign_transport(
            store,
            actor="ada",
            code="trip-002",
            intake_code="intake-002",
            person_slug="kim-keeper",
            pickup_at=FOUND + timedelta(hours=2),
            now=NOW,
        )
    with pytest.raises(InvalidInputError, match="before the animal was found"):
        assign_transport(
            store,
            actor="ada",
            code="trip-003",
            intake_code="intake-002",
            person_slug="kim-keeper",
            pickup_at=FOUND - timedelta(hours=1),
            now=NOW,
        )
