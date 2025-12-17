from datetime import date

import pytest

from helpers import make_driver, make_person, make_vehicle
from rookery.errors import ConflictError, InvalidInputError, StateTransitionError
from rookery.fuel import list_fuel, record_fuel
from rookery.store import Store
from rookery.vehicles import change_vehicle_status, get_vehicle


def fill(store: Store, **overrides: object) -> object:
    values: dict[str, object] = {
        "actor": "ada",
        "vehicle_slug": "rescue-van",
        "person_slug": "kim-keeper",
        "filled_on": date(2026, 5, 1),
        "milli_litres": 40500,
        "cost_cents": 6075,
        "odometer_km": 42500,
    }
    values.update(overrides)
    return record_fuel(store, **values)  # type: ignore[arg-type]


def test_record_fuel_exact_units_and_odometer(store: Store) -> None:
    make_vehicle(store)
    make_driver(store)
    log = fill(store)
    assert log.milli_litres == 40500  # type: ignore[attr-defined]
    assert log.cost_cents == 6075  # type: ignore[attr-defined]
    assert get_vehicle(store, "rescue-van").odometer_km == 42500
    assert [row.id for row in list_fuel(store, "rescue-van")] == [log.id]  # type: ignore[attr-defined]


def test_fuel_refuses_unlicensed_or_backwards(store: Store) -> None:
    make_vehicle(store)
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")
    with pytest.raises(ConflictError, match="driving qualification"):
        fill(store)
    make_driver(store, slug_name="Sam Driver")
    with pytest.raises(InvalidInputError, match="backwards"):
        fill(store, person_slug="sam-driver", odometer_km=100)
    with pytest.raises(InvalidInputError, match="milli_litres"):
        fill(store, person_slug="sam-driver", milli_litres=0)
    change_vehicle_status(store, actor="ada", slug="rescue-van", new_status="maintenance")
    with pytest.raises(StateTransitionError, match="maintenance"):
        fill(store, person_slug="sam-driver")
