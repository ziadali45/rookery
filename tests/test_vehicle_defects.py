from datetime import date

from helpers import make_driver, make_vehicle
from rookery.store import Store
from rookery.vehicle_defects import fix_defect, list_defects, report_defect
from rookery.vehicles import get_vehicle


def test_unsafe_defect_quarantines_until_fixed(store: Store) -> None:
    make_vehicle(store)
    make_driver(store)
    defect = report_defect(
        store,
        actor="ada",
        vehicle_slug="rescue-van",
        reported_by_slug="kim-keeper",
        reported_on=date(2026, 5, 1),
        severity="unsafe",
        description="brake pedal soft",
    )
    assert get_vehicle(store, "rescue-van").status == "maintenance"
    assert [row.id for row in list_defects(store, status="open")] == [defect.id]
    fixed = fix_defect(store, actor="ada", defect_id=defect.id, fixed_on=date(2026, 5, 3))
    assert fixed.status == "fixed"
    assert get_vehicle(store, "rescue-van").status == "active"
