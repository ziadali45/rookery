"""Release assessments: the checklist that gates letting a patient go.

Only a patient in ``ready-for-release`` may be assessed, and only by an
active vet. Three criteria are judged by the assessor with evidence
(mobility, independent feeding, predator awareness); three are derived
from records the centre already holds (weight against the species
minimum, habitat match with the chosen site, quarantine cleared), so an
operator can never simply assert them. The overall result is derived:
any ``fail`` fails the assessment. A passed assessment must be signed
off by a second vet and stays valid for fourteen days.
"""

from __future__ import annotations

from dataclasses import dataclass

from rookery.errors import InvalidInputError
from rookery.records import DictRecord
from rookery.validation import require_choice

MANUAL_CRITERIA = ("mobility", "feeding", "predator-awareness")
DERIVED_CRITERIA = ("weight", "habitat", "quarantine")
CRITERIA = DERIVED_CRITERIA + MANUAL_CRITERIA
CRITERION_RESULTS = ("pass", "fail", "na")
OVERALL_RESULTS = ("passed", "failed")
ASSESSMENT_VALID_DAYS = 14


@dataclass(frozen=True)
class CriterionInput:
    criterion: str
    result: str
    evidence: str = ""


@dataclass(frozen=True)
class ReleaseCriterion(DictRecord):
    criterion: str
    result: str
    evidence: str


@dataclass(frozen=True)
class ReleaseAssessment(DictRecord):
    id: int
    patient_code: str
    assessor_slug: str
    site_slug: str | None
    assessed_on: str
    expires_on: str
    overall: str
    notes: str
    signed_by_slug: str | None
    signed_at: str | None
    criteria: tuple[ReleaseCriterion, ...]
    created_at: str
    updated_at: str


def validate_manual_criteria(criteria: tuple[CriterionInput, ...]) -> tuple[CriterionInput, ...]:
    """Exactly the manual criteria, once each, with evidence for a fail."""
    seen: dict[str, CriterionInput] = {}
    for item in criteria:
        if item.criterion in DERIVED_CRITERIA:
            raise InvalidInputError(
                f"criterion {item.criterion} is derived from records and cannot be asserted"
            )
        require_choice(item.criterion, MANUAL_CRITERIA, field="criterion")
        require_choice(item.result, CRITERION_RESULTS, field=f"{item.criterion} result")
        if item.criterion in seen:
            raise InvalidInputError(f"criterion given twice: {item.criterion}")
        if item.result == "fail" and not item.evidence.strip():
            raise InvalidInputError(f"criterion {item.criterion} failed without evidence")
        seen[item.criterion] = CriterionInput(item.criterion, item.result, item.evidence.strip())
    missing = [name for name in MANUAL_CRITERIA if name not in seen]
    if missing:
        raise InvalidInputError(f"missing criteria: {', '.join(missing)}")
    return tuple(seen[name] for name in MANUAL_CRITERIA)


def derive_overall(criteria: tuple[ReleaseCriterion, ...]) -> str:
    """Passed only when nothing failed; ``na`` never blocks or passes alone."""
    return "failed" if any(item.result == "fail" for item in criteria) else "passed"


def derived_criteria(
    *,
    weight_status: str,
    current_weight_g: int | None,
    release_min_weight_g: int | None,
    species_habitat: str,
    site_habitat: str | None,
    quarantined: bool,
) -> tuple[ReleaseCriterion, ...]:
    """Weight, habitat, and quarantine results from existing records."""
    if weight_status == "met":
        weight = ReleaseCriterion(
            "weight", "pass", f"current {current_weight_g}g meets minimum {release_min_weight_g}g"
        )
    elif weight_status == "not-met":
        weight = ReleaseCriterion(
            "weight", "fail", f"current {current_weight_g}g below minimum {release_min_weight_g}g"
        )
    else:
        weight = ReleaseCriterion("weight", "na", "no species minimum or no recorded weight")
    if site_habitat is None:
        habitat = ReleaseCriterion("habitat", "na", "no release site chosen yet")
    elif site_habitat == species_habitat:
        habitat = ReleaseCriterion("habitat", "pass", f"site habitat {site_habitat} matches")
    else:
        habitat = ReleaseCriterion(
            "habitat", "fail", f"site habitat {site_habitat} is not {species_habitat}"
        )
    quarantine = (
        ReleaseCriterion("quarantine", "fail", "patient is still quarantined")
        if quarantined
        else ReleaseCriterion("quarantine", "pass", "not quarantined")
    )
    return weight, habitat, quarantine
