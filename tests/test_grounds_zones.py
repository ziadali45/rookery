import pytest

from helpers_habitat import make_zone
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.grounds_zones import change_zone_status, get_zone, list_zones
from rookery.store import Store


def test_zone_register_list_and_status(store: Store) -> None:
    zone = make_zone(store)
    assert zone.slug == "north-pond" and zone.status == "active"
    make_zone(store, name="Old Orchard", kind="orchard", area_sqm=900)
    assert [row.slug for row in list_zones(store, kind="pond")] == ["north-pond"]
    rested = change_zone_status(store, actor="ada", slug="north-pond", new_status="resting")
    assert rested.status == "resting"
    assert get_zone(store, "north-pond").area_sqm == 2400
    assert [row.slug for row in list_zones(store, status="active")] == ["old-orchard"]


def test_zone_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="kind"):
        make_zone(store, kind="car-park")
    with pytest.raises(InvalidInputError, match="area_sqm"):
        make_zone(store, area_sqm=0)
    make_zone(store)
    with pytest.raises(StateTransitionError, match="already active"):
        change_zone_status(store, actor="ada", slug="north-pond", new_status="active")
    change_zone_status(store, actor="ada", slug="north-pond", new_status="closed")
    with pytest.raises(StateTransitionError, match="cannot move"):
        change_zone_status(store, actor="ada", slug="north-pond", new_status="resting")
    reopened = change_zone_status(store, actor="ada", slug="north-pond", new_status="active")
    assert reopened.status == "active"
