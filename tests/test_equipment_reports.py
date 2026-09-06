from datetime import date

from helpers import make_equipment, make_person
from rookery.equipment_loans import checkout_equipment
from rookery.equipment_reports import due_equipment, equipment_summary, register_totals
from rookery.store import Store


def test_due_equipment_and_summary(store: Store) -> None:
    make_equipment(store)
    make_equipment(
        store,
        name="Net",
        category="capture",
        calibration_due_on=None,
        test_due_on=None,
        replacement_cents=5000,
    )
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")
    checkout_equipment(
        store,
        actor="ada",
        equipment_slug="net",
        person_slug="kim-keeper",
        checked_out_on=date(2026, 5, 1),
        due_on=date(2026, 5, 8),
    )
    rows = due_equipment(store, as_of=date(2026, 5, 15), within_days=30)
    assert [(row.slug, row.due_state) for row in rows] == [("incubator-one", "due-soon")]
    summary = {row.category: row for row in equipment_summary(store)}
    assert summary["medical"].available == 1
    assert summary["capture"].in_use == 1
    totals = register_totals(store, as_of=date(2026, 5, 9))
    assert totals["assets"] == 2
    assert totals["overdue_loans"] == 1
    assert totals["replacement_cents"] == 125000
