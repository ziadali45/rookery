"""Shared test helpers, split by domain; this is the import surface.

CLI invocation lives in ``helpers_cli``, domain seeds in
``helpers_seed``, and care/release scenarios in ``helpers_care``.
Tests import from here so the split stays an internal detail.
"""

from __future__ import annotations

from helpers_care import (
    PASSING_CRITERIA,
    assess_kite,
    seed_active_care_plan,
    seed_ready_patient,
    seed_released_patient,
)
from helpers_cli import (
    add_cost_cli,
    add_enclosure_cli,
    add_exam_cli,
    add_grant_cli,
    add_person_cli,
    add_shift_cli,
    add_species_cli,
    add_stock_item_cli,
    admit_patient_cli,
    create_care_plan_cli,
    json_out,
    json_rows,
    receive_batch_cli,
    run_cli,
    run_cli_json,
    set_budget_cli,
)
from helpers_clinical import ADMITTED, clinical_store, invoke, seed_glucose
from helpers_fleet import make_coshh, make_driver, make_equipment, make_risk, make_vehicle
from helpers_foster import foster_store, make_checked_carer, make_in_care_patient, make_placement
from helpers_seed import (
    make_enclosure,
    make_patient,
    make_person,
    make_species,
    make_stock_item,
    qualify_person,
    receive_stock,
    seed_kite_and_aviary,
)

__all__ = [
    "ADMITTED",
    "PASSING_CRITERIA",
    "add_cost_cli",
    "add_enclosure_cli",
    "add_exam_cli",
    "add_grant_cli",
    "add_person_cli",
    "add_shift_cli",
    "add_species_cli",
    "add_stock_item_cli",
    "admit_patient_cli",
    "assess_kite",
    "clinical_store",
    "create_care_plan_cli",
    "foster_store",
    "invoke",
    "json_out",
    "json_rows",
    "make_checked_carer",
    "make_coshh",
    "make_driver",
    "make_enclosure",
    "make_equipment",
    "make_in_care_patient",
    "make_patient",
    "make_person",
    "make_placement",
    "make_risk",
    "make_species",
    "make_stock_item",
    "make_vehicle",
    "qualify_person",
    "receive_batch_cli",
    "receive_stock",
    "run_cli",
    "run_cli_json",
    "seed_active_care_plan",
    "seed_glucose",
    "seed_kite_and_aviary",
    "seed_ready_patient",
    "seed_released_patient",
    "set_budget_cli",
]
