from datetime import date

from helpers import make_equipment, make_person
from rookery.equipment_loans import checkout_equipment, return_equipment
from rookery.equipment_tests import record_test
from rookery.equipment_timeline import equipment_timeline
from rookery.store import Store


def test_equipment_timeline_unions_sources(store: Store) -> None:
    make_equipment(store)
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")
    record_test(
        store,
        actor="ada",
        equipment_slug="incubator-one",
        tested_on=date(2026, 4, 20),
        kind="calibration",
        result="pass",
        next_due_on=date(2027, 4, 20),
    )
    loan = checkout_equipment(
        store,
        actor="ada",
        equipment_slug="incubator-one",
        person_slug="kim-keeper",
        checked_out_on=date(2026, 5, 1),
        due_on=date(2026, 5, 8),
    )
    return_equipment(store, actor="ada", loan_id=loan.id, returned_on=date(2026, 5, 7))
    events = equipment_timeline(store, "incubator-one")
    assert [event.kind for event in events] == ["test:calibration", "checkout", "return"]
