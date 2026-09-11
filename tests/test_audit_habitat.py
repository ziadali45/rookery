from helpers_habitat import make_invasive_case, make_trap, make_water_test
from rookery.audit import list_audit
from rookery.camera_traps import record_battery
from rookery.store import Store


def test_habitat_mutations_are_audited(store: Store) -> None:
    make_water_test(store)
    make_invasive_case(store)
    trap = make_trap(store)
    record_battery(store, actor="ada", slug=trap.slug, battery_percent=80)
    actions = {entry.action for entry in list_audit(store, actor="ada")}
    assert {"water:test", "invasive:treat", "trap:battery"} <= actions
    zone_entries = list_audit(store, entity="grounds_zone", entity_id="north-pond")
    assert zone_entries and all(entry.actor == "ada" for entry in zone_entries)
