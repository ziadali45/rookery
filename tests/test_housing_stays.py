"""Housing stays open and close with assignment changes."""

from __future__ import annotations

from helpers_seed import make_enclosure, make_patient, make_species
from rookery.housing import house_patient, move_patient, unhouse_patient
from rookery.store import Store


def stays(store: Store) -> list[tuple[str, str | None]]:
    rows = store.connection.execute(
        "SELECT enclosures.slug AS slug, housing_stays.ends_at AS ends_at"
        " FROM housing_stays JOIN enclosures ON enclosures.id = housing_stays.enclosure_id"
        " ORDER BY housing_stays.id"
    ).fetchall()
    return [(str(row["slug"]), row["ends_at"]) for row in rows]


def test_house_move_unhouse_stays(store: Store) -> None:
    make_species(store)
    make_enclosure(store)
    make_enclosure(store, name="South Aviary")
    make_patient(store)
    house_patient(store, actor="ada", code="kite-001", enclosure_slug="north-aviary")
    move_patient(store, actor="ada", code="kite-001", enclosure_slug="south-aviary")
    rows = stays(store)
    assert rows[0][0] == "north-aviary" and rows[0][1] is not None
    assert rows[1] == ("south-aviary", None)
    unhouse_patient(store, actor="ada", code="kite-001")
    assert stays(store)[1][1] is not None
