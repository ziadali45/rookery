"""Medication instructions and exact dose arithmetic.

Dose rates are milli-milligrams per kilogram, stored as integers so a
prescribed rate never passes through binary floating point. A computed
dose is milli-milligrams, rounded half-up: the rate times the weight in
grams, divided by one thousand.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass

from rookery.errors import InvalidInputError
from rookery.validation import require_choice, require_name

MEDICATION_ROUTES = ("oral", "topical", "injection", "inhaled", "ocular")


@dataclass(frozen=True)
class MedicationInstruction:
    name: str
    dose_milli_mg_per_kg: int
    frequency_hours: int
    route: str


@dataclass(frozen=True)
class MedicationItem(MedicationInstruction):
    id: int = 0


@dataclass(frozen=True)
class DoseCalculation:
    medication_name: str
    weight_g: int
    dose_milli_mg_per_kg: int
    dose_milli_mg: int
    frequency_hours: int
    route: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def validate_medications(
    medications: Sequence[MedicationInstruction],
) -> list[MedicationInstruction]:
    """Refuse duplicate names, non-positive rates, and unknown routes."""
    seen: set[str] = set()
    validated: list[MedicationInstruction] = []
    for item in medications:
        name = require_name(item.name, field="medication name")
        if name.lower() in seen:
            raise InvalidInputError(f"duplicate medication in plan: {name}")
        seen.add(name.lower())
        if item.dose_milli_mg_per_kg <= 0:
            raise InvalidInputError(f"dose rate for {name} must be positive")
        if not 1 <= item.frequency_hours <= 168:
            raise InvalidInputError(f"frequency_hours for {name} must be between 1 and 168")
        require_choice(item.route, MEDICATION_ROUTES, field="route")
        validated.append(
            MedicationInstruction(
                name=name,
                dose_milli_mg_per_kg=item.dose_milli_mg_per_kg,
                frequency_hours=item.frequency_hours,
                route=item.route,
            )
        )
    return validated


def dose_milli_mg(dose_milli_mg_per_kg: int, weight_g: int) -> int:
    """Dose in milli-mg for a patient of ``weight_g``, rounded half-up."""
    if dose_milli_mg_per_kg <= 0:
        raise InvalidInputError(f"dose rate must be positive: {dose_milli_mg_per_kg}")
    if weight_g <= 0:
        raise InvalidInputError(f"weight_g must be positive: {weight_g}")
    return (dose_milli_mg_per_kg * weight_g + 500) // 1000
