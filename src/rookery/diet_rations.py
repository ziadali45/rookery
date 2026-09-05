"""Daily ration derivation: plan items scaled by current weight.

Ration milli-grams = weight_g * grams_per_kg_milli / 1000, rounded
half-up to whole milli-grams. An unknown weight refuses the ration
instead of silently feeding zero; an inactive plan refuses too.
"""

from __future__ import annotations

from dataclasses import dataclass

from rookery.diet_items import list_diet_items
from rookery.diet_plans import get_diet_plan
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.records import DictRecord
from rookery.store import Store
from rookery.weights import weight_summary


@dataclass(frozen=True)
class RationLine(DictRecord):
    food_name: str
    grams_per_kg_milli: int
    ration_milli_g: int


@dataclass(frozen=True)
class DailyRation(DictRecord):
    patient_code: str
    plan_slug: str
    weight_g: int
    total_milli_g: int
    lines: tuple[RationLine, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "patient_code": self.patient_code,
            "plan_slug": self.plan_slug,
            "weight_g": self.weight_g,
            "total_milli_g": self.total_milli_g,
            "lines": [line.to_dict() for line in self.lines],
        }


def daily_ration(store: Store, patient_code: str, plan_slug: str) -> DailyRation:
    plan = get_diet_plan(store, plan_slug)
    if not plan.active:
        raise StateTransitionError(f"diet plan is inactive: {plan_slug}")
    summary = weight_summary(store, patient_code)
    if summary.current_weight_g is None:
        raise InvalidInputError(f"no recorded weight for patient: {patient_code}")
    weight_g = summary.current_weight_g
    lines = tuple(
        RationLine(
            food_name=item.food_name,
            grams_per_kg_milli=item.grams_per_kg_milli,
            ration_milli_g=(weight_g * item.grams_per_kg_milli + 500) // 1000,
        )
        for item in list_diet_items(store, plan_slug)
    )
    total = sum(line.ration_milli_g for line in lines)
    return DailyRation(patient_code, plan_slug, weight_g, total, lines)
