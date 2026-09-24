"""Analytics report commands: parse, call the domain, format.

Every report takes an inclusive ``--from``/``--to`` period and emits
text rows or JSON; an empty report is a negative answer (exit 1).
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from rookery.analytics_admissions import admissions_grouped
from rookery.analytics_costs import cost_per_patient_day
from rookery.analytics_donations import donation_conversion
from rookery.analytics_intake import intake_conversion, intake_grouped
from rookery.analytics_mortality import mortality_by_species
from rookery.analytics_outcomes import outcomes_by_status, release_rate
from rookery.analytics_staff import staff_hours_by_role
from rookery.analytics_stay import length_of_stay
from rookery.analytics_transports import transport_summary
from rookery.analytics_utilisation import enclosure_utilisation
from rookery.cli_common import add_command, add_group, add_period, parse_period
from rookery.errors import InvalidInputError
from rookery.render import Record, emit_record, emit_records, emit_records_csv
from rookery.store import Store


def _grouped(
    args: argparse.Namespace,
    records: Sequence[Record],
    *,
    columns: list[str],
    empty_text: str,
) -> int:
    if getattr(args, "csv", False):
        return emit_records_csv(records, columns=columns)
    return emit_records(records, as_json=args.json, columns=columns, empty_text=empty_text)


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    report = add_group(commands, "report", "analytics over centre records")
    admissions = add_command(report, "admissions", "admissions grouped")
    admissions.add_argument(
        "--by", choices=("species", "month", "cause", "age-class"), default="species"
    )
    add_period(admissions)
    admissions.add_argument("--csv", action="store_true", help="emit CSV rows")
    outcomes = add_command(report, "outcomes", "patients by status")
    add_period(outcomes)
    outcomes.add_argument("--csv", action="store_true", help="emit CSV rows")
    rate = add_command(report, "release-rate", "release and mortality rates")
    add_period(rate)
    stay = add_command(report, "stay", "length-of-stay distribution")
    stay.add_argument("--species", default=None)
    add_period(stay)
    mortality = add_command(report, "mortality", "mortality by species")
    add_period(mortality)
    mortality.add_argument("--csv", action="store_true", help="emit CSV rows")
    utilisation = add_command(report, "utilisation", "enclosure utilisation")
    utilisation.add_argument("--from", dest="start", required=True, help="YYYY-MM-DD")
    utilisation.add_argument("--to", dest="end", required=True, help="YYYY-MM-DD")
    staff = add_command(report, "staff-hours", "staff hours by role")
    add_period(staff)
    staff.add_argument("--csv", action="store_true", help="emit CSV rows")
    cost = add_command(report, "cost-per-day", "cost per patient-day")
    add_period(cost)
    conversion = add_command(report, "donation-conversion", "donor conversion")
    add_period(conversion)
    intake = add_command(report, "intake", "finder reports grouped")
    intake.add_argument(
        "--by", choices=("condition", "status", "outcome", "month"), default="condition"
    )
    add_period(intake)
    intake.add_argument("--csv", action="store_true", help="emit CSV rows")
    intake_rate = add_command(report, "intake-conversion", "intake admission rate")
    add_period(intake_rate)
    transports = add_command(report, "transports", "transport completion")
    add_period(transports)


def run(store: Store, args: argparse.Namespace) -> int:
    start, end = parse_period(args)
    if args.report_command == "admissions":
        return _grouped(
            args,
            admissions_grouped(store, by=args.by, start=start, end=end),
            columns=["group_key", "item_count", "share_bp"],
            empty_text="no admissions in period",
        )
    if args.report_command == "outcomes":
        return _grouped(
            args,
            outcomes_by_status(store, start=start, end=end),
            columns=["group_key", "item_count", "share_bp"],
            empty_text="no patients in period",
        )
    if args.report_command == "stay":
        stay = length_of_stay(store, species_slug=args.species, start=start, end=end)
        text = (
            f"patients {stay.patient_count}, median {stay.median_days} days,"
            f" quartiles {stay.first_quartile_days}-{stay.third_quartile_days},"
            f" range {stay.min_days}-{stay.max_days}"
        )
        return emit_record(stay, as_json=args.json, text=text)
    if args.report_command == "mortality":
        return _grouped(
            args,
            mortality_by_species(store, start=start, end=end),
            columns=["species_slug", "closed_count", "deceased_count", "mortality_rate_bp"],
            empty_text="no closed patients in period",
        )
    if args.report_command == "utilisation":
        if start is None or end is None:
            raise InvalidInputError("utilisation report needs --from and --to")
        used = enclosure_utilisation(store, start=start, end=end)
        text = (
            f"occupied {used.occupied_unit_days} of {used.capacity_unit_days}"
            f" unit-days ({used.utilisation_bp} bp)"
        )
        return emit_record(used, as_json=args.json, text=text)
    if args.report_command == "staff-hours":
        return _grouped(
            args,
            staff_hours_by_role(store, start=start, end=end),
            columns=["role", "shift_count", "person_count", "minutes", "share_bp"],
            empty_text="no shifts in period",
        )
    if args.report_command == "cost-per-day":
        cost = cost_per_patient_day(store, start=start, end=end)
        text = (
            f"patient-days {cost.patient_days}, costs {cost.costs_cents} cents,"
            f" {cost.cents_per_patient_day_milli} milli-cents per patient-day"
        )
        return emit_record(cost, as_json=args.json, text=text)
    if args.report_command == "donation-conversion":
        conv = donation_conversion(store, start=start, end=end)
        text = (
            f"donors {conv.giving_donors} of {conv.registered_donors} gave"
            f" ({conv.conversion_bp} bp), repeat {conv.repeat_rate_bp} bp"
        )
        return emit_record(conv, as_json=args.json, text=text)
    if args.report_command == "intake":
        return _grouped(
            args,
            intake_grouped(store, by=args.by, start=start, end=end),
            columns=["group_key", "item_count", "share_bp"],
            empty_text="no intake reports in period",
        )
    if args.report_command == "intake-conversion":
        intake_conv = intake_conversion(store, start=start, end=end)
        text = (
            f"reports {intake_conv.report_count}, admitted {intake_conv.admitted_count}"
            f" ({intake_conv.admission_rate_bp} bp of closed),"
            f" open {intake_conv.open_count}"
        )
        return emit_record(intake_conv, as_json=args.json, text=text)
    if args.report_command == "transports":
        summary = transport_summary(store, start=start, end=end)
        text = (
            f"transports {summary.transport_count},"
            f" completed {summary.completed_count}"
            f" ({summary.completion_rate_bp} bp),"
            f" mean {summary.mean_duration_minutes} minutes"
        )
        return emit_record(summary, as_json=args.json, text=text)
    result = release_rate(store, start=start, end=end)
    text = (
        f"closed {result.closed_count}, released {result.released_count}"
        f" ({result.release_rate_bp} bp), deceased {result.deceased_count}"
        f" ({result.mortality_rate_bp} bp)"
    )
    return emit_record(result, as_json=args.json, text=text)
