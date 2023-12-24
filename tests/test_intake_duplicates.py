from datetime import timedelta

import pytest

from rookery.errors import ConflictError, StateTransitionError
from rookery.intake_duplicates import find_possible_duplicates, mark_duplicate
from rookery.store import Store
from test_intake import FOUND, NOW, make_report


def test_possible_duplicates_match_species_location_window(store: Store) -> None:
    make_report(store, code="intake-a", species_guess="Red Kite")
    make_report(
        store,
        code="intake-b",
        species_guess="red  kite",
        found_location=" riverside   PATH ",
        found_at=FOUND + timedelta(days=1),
        now=FOUND + timedelta(days=10),
    )
    make_report(store, code="intake-c", species_guess="buzzard")
    make_report(
        store,
        code="intake-d",
        species_guess="red kite",
        found_at=FOUND + timedelta(days=9),
        now=FOUND + timedelta(days=10),
    )
    found = find_possible_duplicates(store, "intake-a")
    assert [row.code for row in found] == ["intake-b"]


def test_mark_duplicate_closes_and_links(store: Store) -> None:
    make_report(store, code="intake-a", species_guess="kite")
    make_report(store, code="intake-b", species_guess="kite")
    marked = mark_duplicate(store, actor="ada", code="intake-b", duplicate_of="intake-a", now=NOW)
    assert marked.status == "closed"
    assert marked.duplicate_of_code == "intake-a"
    assert marked.closed_at is not None
    with pytest.raises(ConflictError, match="itself"):
        mark_duplicate(store, actor="ada", code="intake-a", duplicate_of="intake-a")
    with pytest.raises(StateTransitionError, match="not open"):
        mark_duplicate(store, actor="ada", code="intake-b", duplicate_of="intake-a")
