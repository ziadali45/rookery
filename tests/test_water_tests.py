from datetime import date

import pytest

from helpers_habitat import make_water_test, make_zone
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.grounds_zones import change_zone_status
from rookery.store import Store
from rookery.water_tests import list_water_tests


def test_water_verdict_derived_from_thresholds(store: Store) -> None:
    good = make_water_test(store)
    assert good.verdict == "pass" and good.zone_slug == "north-pond"
    acidic = make_water_test(store, tested_on=date(2026, 6, 2), ph_milli=6000)
    assert acidic.verdict == "fail"
    low_oxygen = make_water_test(store, tested_on=date(2026, 6, 3), dissolved_oxygen_milli=4999)
    assert low_oxygen.verdict == "fail"
    boundary = make_water_test(
        store,
        tested_on=date(2026, 6, 4),
        ph_milli=8500,
        dissolved_oxygen_milli=5000,
        ammonia_milli=500,
    )
    assert boundary.verdict == "pass"
    assert [row.id for row in list_water_tests(store, verdict="fail")] == [
        low_oxygen.id,
        acidic.id,
    ]
    assert len(list_water_tests(store, zone_slug="north-pond")) == 4


def test_water_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="ph_milli"):
        make_water_test(store, ph_milli=14001)
    with pytest.raises(InvalidInputError, match="ammonia_milli"):
        make_water_test(store, ammonia_milli=-1)
    make_zone(store, name="High Meadow", kind="meadow")
    with pytest.raises(InvalidInputError, match="pond or wetland"):
        make_water_test(store, zone_slug="high-meadow")
    change_zone_status(store, actor="ada", slug="north-pond", new_status="closed")
    with pytest.raises(StateTransitionError, match="closed"):
        make_water_test(store)
    with pytest.raises(InvalidInputError, match="verdict"):
        list_water_tests(store, verdict="murky")
