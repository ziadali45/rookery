from datetime import timedelta

import pytest

from helpers import make_driver, make_person
from rookery.errors import ConflictError, InvalidInputError
from rookery.intake import get_intake_report
from rookery.store import Store
from rookery.transports import assign_transport, list_transports, transition_transport
from test_intake import FOUND, NOW, make_report


def seed_driver(store: Store) -> None:
    make_driver(store)


def test_assign_transport_refuses_unlicensed_driver(store: Store) -> None:
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")
    make_report(store)
    with pytest.raises(ConflictError, match="driving qualification"):
        assign_transport(
            store,
            actor="ada",
            code="trip-001",
            intake_code="intake-001",
            person_slug="kim-keeper",
            pickup_at=FOUND + timedelta(hours=1),
            now=NOW,
        )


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


def test_transport_lifecycle_and_cancel_returns_to_queue(store: Store) -> None:
    seed_driver(store)
    make_report(store)
    assign_transport(
        store,
        actor="ada",
        code="trip-001",
        intake_code="intake-001",
        person_slug="kim-keeper",
        pickup_at=FOUND + timedelta(hours=1),
        now=NOW,
    )
    for status in ("en-route", "arrived"):
        moved = transition_transport(
            store, actor="ada", code="trip-001", new_status=status, now=NOW
        )
        assert moved.status == status
    done = transition_transport(
        store,
        actor="ada",
        code="trip-001",
        new_status="completed",
        dropoff_at=FOUND + timedelta(hours=3),
        now=NOW,
    )
    assert done.dropoff_at is not None
    assert [row.code for row in list_transports(store, status="completed")] == ["trip-001"]
    make_report(store, code="intake-002")
    assign_transport(
        store,
        actor="ada",
        code="trip-002",
        intake_code="intake-002",
        person_slug="kim-keeper",
        pickup_at=FOUND + timedelta(hours=5),
        now=NOW,
    )
    with pytest.raises(InvalidInputError, match="reason"):
        transition_transport(store, actor="ada", code="trip-002", new_status="cancelled")
    transition_transport(
        store,
        actor="ada",
        code="trip-002",
        new_status="cancelled",
        reason="finder brought it in",
        now=NOW,
    )
    assert get_intake_report(store, "intake-002").status == "triaged"
