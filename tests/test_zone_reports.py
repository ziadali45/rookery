from helpers_habitat import make_invasive_case, make_trap, make_water_test, make_zone
from rookery.grounds_zones import change_zone_status
from rookery.store import Store
from rookery.zone_reports import zone_area_by_kind, zone_area_by_status, zone_load


def test_zone_area_by_kind(store: Store) -> None:
    make_zone(store)
    make_zone(store, name="West Wood", kind="woodland", area_sqm=18000)
    make_zone(store, name="East Wood", kind="woodland", area_sqm=9000)
    change_zone_status(store, actor="ada", slug="east-wood", new_status="resting")
    rows = zone_area_by_kind(store)
    assert [(row.kind, row.zones, row.active_zones, row.area_sqm) for row in rows] == [
        ("woodland", 2, 1, 27000),
        ("pond", 1, 1, 2400),
    ]
    by_status = zone_area_by_status(store)
    assert [(row.status, row.zones, row.area_sqm) for row in by_status] == [
        ("active", 2, 20400),
        ("resting", 1, 9000),
    ]


def test_zone_load(store: Store) -> None:
    make_water_test(store)
    make_invasive_case(store)
    make_trap(store)
    rows = zone_load(store)
    assert len(rows) == 1
    assert rows[0].zone_slug == "north-pond"
    assert rows[0].deployed_traps == 1
    assert rows[0].open_invasive_cases == 1
    assert rows[0].water_tests == 1
    assert rows[0].tree_surveys == 0
