from helpers_habitat import make_trap, make_water_test
from rookery.exchange import export_bundle, group_tables, import_bundle
from rookery.grounds_zones import list_zones
from rookery.store import Store
from rookery.water_tests import list_water_tests


def test_habitat_group_round_trip(store: Store) -> None:
    make_water_test(store)
    make_trap(store)
    assert group_tables("habitat")[0] == "grounds_zones"
    assert set(group_tables("habitat")) == {
        "grounds_zones",
        "water_tests",
        "tree_surveys",
        "invasive_control",
        "camera_traps",
        "trap_captures",
    }
    bundle = export_bundle(store, group="all")
    target = Store.in_memory()
    import_bundle(target, bundle, actor="ada")
    assert [zone.slug for zone in list_zones(target)] == ["north-pond"]
    assert len(list_water_tests(target)) == 1
