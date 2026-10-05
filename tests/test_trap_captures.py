from datetime import datetime, timezone

UTC = timezone.utc

import pytest

from helpers_habitat import make_trap
from helpers_seed import make_species
from rookery.camera_traps import change_trap_status
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.store import Store
from rookery.trap_captures import list_captures, record_capture

NOW = datetime(2026, 7, 1, 12, 0, tzinfo=UTC)


def test_capture_record_and_list(store: Store) -> None:
    make_species(store)
    trap = make_trap(store)
    capture = record_capture(
        store,
        actor="ada",
        trap_slug=trap.slug,
        captured_at=datetime(2026, 6, 20, 3, 15, tzinfo=UTC),
        species_slug="red-kite",
        individual_count=2,
        confidence="probable",
        now=NOW,
    )
    assert capture.species_slug == "red-kite" and capture.individual_count == 2
    unidentified = record_capture(
        store,
        actor="ada",
        trap_slug=trap.slug,
        captured_at=datetime(2026, 6, 21, 3, 15, tzinfo=UTC),
        confidence="possible",
        now=NOW,
    )
    assert unidentified.species_slug is None
    rows = list_captures(store, trap_slug=trap.slug)
    assert [row.id for row in rows] == [unidentified.id, capture.id]
    assert [row.id for row in list_captures(store, species_slug="red-kite")] == [capture.id]


def test_capture_refusals(store: Store) -> None:
    trap = make_trap(store)
    with pytest.raises(InvalidInputError, match="confidence"):
        record_capture(
            store,
            actor="ada",
            trap_slug=trap.slug,
            captured_at=NOW,
            confidence="surely",
            now=NOW,
        )
    with pytest.raises(InvalidInputError, match="future"):
        record_capture(
            store,
            actor="ada",
            trap_slug=trap.slug,
            captured_at=datetime(2026, 7, 2, tzinfo=UTC),
            now=NOW,
        )
    with pytest.raises(InvalidInputError, match="before the trap"):
        record_capture(
            store,
            actor="ada",
            trap_slug=trap.slug,
            captured_at=datetime(2026, 5, 1, tzinfo=UTC),
            now=NOW,
        )
    change_trap_status(store, actor="ada", slug=trap.slug, new_status="stored")
    with pytest.raises(StateTransitionError, match="not deployed"):
        record_capture(store, actor="ada", trap_slug=trap.slug, captured_at=NOW, now=NOW)
