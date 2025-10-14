"""Fleet and safety headline summary for operators."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.coshh_reports import coshh_summary
from rookery.drills import drill_currency
from rookery.equipment_reports import register_totals
from rookery.records import DictRecord
from rookery.risk_reports import risk_summary
from rookery.store import Store
from rookery.vehicle_reports import fleet_summary


@dataclass(frozen=True)
class FleetSafetySummary(DictRecord):
    as_of: str
    vehicles: int
    vehicles_overdue: int
    equipment: int
    equipment_overdue: int
    overdue_loans: int
    risks: int
    risks_overdue: int
    coshh_in_use: int
    coshh_overdue: int
    drills_overdue_or_never: int


def fleet_safety_summary(store: Store, *, as_of: date) -> FleetSafetySummary:
    vehicles = fleet_summary(store, as_of=as_of)
    equipment = register_totals(store, as_of=as_of)
    risks = risk_summary(store, as_of=as_of)
    coshh = coshh_summary(store, as_of=as_of)
    drills = drill_currency(store, as_of=as_of)
    return FleetSafetySummary(
        as_of=as_of.isoformat(),
        vehicles=vehicles["vehicles"],
        vehicles_overdue=vehicles["overdue"],
        equipment=equipment["assets"],
        equipment_overdue=equipment["overdue"],
        overdue_loans=equipment["overdue_loans"],
        risks=risks["assessments"],
        risks_overdue=risks["overdue"],
        coshh_in_use=coshh["in_use"],
        coshh_overdue=coshh["overdue"],
        drills_overdue_or_never=sum(1 for row in drills if row.state in ("overdue", "never")),
    )
