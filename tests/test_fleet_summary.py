from datetime import date

from helpers import make_coshh, make_equipment, make_risk, make_vehicle
from rookery.fleet_summary import fleet_safety_summary
from rookery.store import Store


def test_fleet_safety_summary(store: Store) -> None:
    make_vehicle(store)
    make_equipment(store)
    make_risk(store)
    make_coshh(store)
    summary = fleet_safety_summary(store, as_of=date(2027, 2, 1))
    assert summary.vehicles == 1 and summary.vehicles_overdue == 1
    assert summary.equipment == 1 and summary.equipment_overdue == 1
    assert summary.risks == 1 and summary.risks_overdue == 1
    assert summary.coshh_in_use == 1 and summary.coshh_overdue == 1
    assert summary.drills_overdue_or_never == 5
