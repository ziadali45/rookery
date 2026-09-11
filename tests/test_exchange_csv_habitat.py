from helpers_habitat import make_water_test
from rookery.exchange_csv import export_csv
from rookery.store import Store


def test_habitat_csv_exports(store: Store) -> None:
    make_water_test(store)
    zones = export_csv(store, kind="zones").splitlines()
    assert zones[0] == "slug,name,kind,area_sqm,status"
    assert zones[1] == "north-pond,North Pond,pond,2400,active"
    water = export_csv(store, kind="water-tests").splitlines()
    assert water[1].startswith("north-pond,2026-06-01,")
    captures = export_csv(store, kind="captures").splitlines()
    assert captures == ["trap,captured_at,species,individual_count,confidence"]
