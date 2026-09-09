"""CLI for research projects, samples, custody, and publications."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_as_of,
    add_choice_filter,
    add_command,
    add_group,
    add_optional_on,
    add_required,
    add_slug_command,
    add_to_status,
    emit_list,
    parse_as_of,
    parse_optional_date,
)
from rookery.cli_research_reports import REPORT_VERBS, register_reports, run_report
from rookery.ethics_renewal import renew_ethics
from rookery.publications import (
    PUBLICATION_STATUSES,
    add_publication,
    change_publication_status,
    list_publications,
)
from rookery.render import emit_record
from rookery.research_milestones import add_milestone, complete_milestone, list_milestones
from rookery.research_projects import (
    PROJECT_STATUSES,
    create_project,
    get_project,
    list_projects,
)
from rookery.research_samples import SAMPLE_STATUSES, SAMPLE_UNITS, collect_sample, list_samples
from rookery.research_status import change_project_status
from rookery.sample_custody import CUSTODY_EVENTS, custody_history, record_custody
from rookery.sample_status import change_sample_status
from rookery.store import Store
from rookery.validation import parse_date

_COLUMNS = ["slug", "lead_slug", "status", "ethics_validity", "ethics_expires_on"]


def register(commands: SubParsers) -> None:
    group = add_group(commands, "research", "research projects and samples")
    add = add_command(group, "project-add", "register a research project", actor=True)
    add_required(
        add,
        "--name",
        "--lead",
        "--ethics-body",
        "--ethics-approved-on",
        "--ethics-expires-on",
        "--starts-on",
    )
    add.add_argument("--ethics-ref", default="")
    add.add_argument("--ends-on", default=None)
    listing = add_command(group, "project-list", "list research projects")
    add_choice_filter(listing, "--status", PROJECT_STATUSES)
    add_as_of(listing)
    show = add_slug_command(group, "project-show", "show one project")
    add_as_of(show)
    status = add_slug_command(group, "project-status", "change project status", actor=True)
    add_to_status(status, PROJECT_STATUSES)
    add_optional_on(status)
    collect = add_command(group, "sample-collect", "collect a research sample", actor=True)
    add_required(collect, "--project", "--sample-type", "--collected-on", "--collected-by")
    collect.add_argument("--quantity-milli", type=int, required=True)
    collect.add_argument("--unit", required=True, choices=SAMPLE_UNITS)
    collect.add_argument("--patient", default=None)
    collect.add_argument("--storage-location", default="")
    samples = add_command(group, "sample-list", "list research samples")
    samples.add_argument("--project", default=None)
    samples.add_argument("--patient", default=None)
    add_choice_filter(samples, "--status", SAMPLE_STATUSES)
    sample_status = add_command(group, "sample-status", "change sample status", actor=True)
    sample_status.add_argument("sample_id", type=int)
    add_to_status(sample_status, SAMPLE_STATUSES)
    add_required(sample_status, "--holder")
    add_optional_on(sample_status)
    custody = add_command(group, "custody-add", "record a custody hand-off", actor=True)
    custody.add_argument("sample_id", type=int)
    custody.add_argument("--event", required=True, choices=CUSTODY_EVENTS)
    add_required(custody, "--to-holder", "--on")
    custody.add_argument("--notes", default="")
    history = add_command(group, "custody-list", "chain of custody for a sample")
    history.add_argument("sample_id", type=int)
    pub_add = add_command(group, "publication-add", "log a publication", actor=True)
    add_required(pub_add, "--title", "--authors")
    pub_add.add_argument("--project", default=None)
    pub_add.add_argument("--venue", default="")
    pub_add.add_argument("--doi", default="")
    pub_list = add_command(group, "publication-list", "list publications")
    add_choice_filter(pub_list, "--status", PUBLICATION_STATUSES)
    pub_list.add_argument("--project", default=None)
    pub_status = add_slug_command(
        group, "publication-status", "change publication status", actor=True
    )
    add_to_status(pub_status, PUBLICATION_STATUSES)
    pub_status.add_argument("--published-on", default=None)
    milestone = add_command(group, "milestone-add", "add a project milestone", actor=True)
    add_required(milestone, "--project", "--label", "--due-on")
    milestones = add_command(group, "milestone-list", "list project milestones")
    milestones.add_argument("--project", default=None)
    milestones.add_argument("--open-only", action="store_true")
    complete = add_command(group, "milestone-complete", "complete a milestone", actor=True)
    complete.add_argument("milestone_id", type=int)
    add_required(complete, "--on")
    renew = add_slug_command(group, "ethics-renew", "renew ethics approval", actor=True)
    add_required(renew, "--approved-on", "--expires-on")
    renew.add_argument("--ethics-ref", default="")
    register_reports(group)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.research_command
    if verb in REPORT_VERBS:
        return run_report(store, args)
    if verb == "project-add":
        project = create_project(
            store,
            actor=args.actor,
            name=args.name,
            lead_slug=args.lead,
            ethics_body=args.ethics_body,
            ethics_ref=args.ethics_ref,
            ethics_approved_on=parse_date(args.ethics_approved_on, field="ethics-approved-on"),
            ethics_expires_on=parse_date(args.ethics_expires_on, field="ethics-expires-on"),
            starts_on=parse_date(args.starts_on, field="starts-on"),
            ends_on=parse_optional_date(args.ends_on, field="ends-on"),
        )
        return emit_record(
            project,
            as_json=args.json,
            text=f"{project.slug} ethics until {project.ethics_expires_on}",
        )
    if verb == "project-list":
        return emit_list(
            list_projects(store, status=args.status, as_of=parse_as_of(args)),
            args,
            _COLUMNS,
            "no research projects",
        )
    if verb == "ethics-renew":
        project = renew_ethics(
            store,
            actor=args.actor,
            slug=args.slug,
            approved_on=parse_date(args.approved_on, field="approved-on"),
            expires_on=parse_date(args.expires_on, field="expires-on"),
            ethics_ref=args.ethics_ref,
        )
        return emit_record(
            project,
            as_json=args.json,
            text=f"{project.slug} ethics until {project.ethics_expires_on}",
        )
    if verb == "milestone-add":
        milestone = add_milestone(
            store,
            actor=args.actor,
            project_slug=args.project,
            label=args.label,
            due_on=parse_date(args.due_on, field="due-on"),
        )
        return emit_record(
            milestone,
            as_json=args.json,
            text=f"milestone {milestone.id} due {milestone.due_on}",
        )
    if verb == "milestone-list":
        return emit_list(
            list_milestones(store, args.project, open_only=args.open_only),
            args,
            ["id", "project_slug", "label", "due_on", "completed_on"],
            "no milestones",
        )
    if verb == "milestone-complete":
        milestone = complete_milestone(
            store,
            actor=args.actor,
            milestone_id=args.milestone_id,
            completed_on=parse_date(args.on, field="on"),
        )
        return emit_record(
            milestone,
            as_json=args.json,
            text=f"milestone {milestone.id} completed {milestone.completed_on}",
        )
    if verb == "publication-add":
        pub = add_publication(
            store,
            actor=args.actor,
            title=args.title,
            authors=args.authors,
            project_slug=args.project,
            venue=args.venue,
            doi=args.doi,
        )
        return emit_record(pub, as_json=args.json, text=f"{pub.slug} {pub.status}")
    if verb == "publication-list":
        return emit_list(
            list_publications(store, status=args.status, project_slug=args.project),
            args,
            ["slug", "title", "venue", "status", "published_on"],
            "no publications",
        )
    if verb == "publication-status":
        pub = change_publication_status(
            store,
            actor=args.actor,
            slug=args.slug,
            new_status=args.to,
            published_on=parse_optional_date(args.published_on, field="published-on"),
        )
        return emit_record(pub, as_json=args.json, text=f"{pub.slug} {pub.status}")
    if verb == "sample-status":
        sample = change_sample_status(
            store,
            actor=args.actor,
            sample_id=args.sample_id,
            new_status=args.to,
            holder=args.holder,
            on=parse_optional_date(args.on, field="on"),
        )
        return emit_record(sample, as_json=args.json, text=f"sample {sample.id} {sample.status}")
    if verb == "custody-add":
        event = record_custody(
            store,
            actor=args.actor,
            sample_id=args.sample_id,
            event=args.event,
            to_holder=args.to_holder,
            occurred_on=parse_date(args.on, field="on"),
            notes=args.notes,
        )
        return emit_record(
            event,
            as_json=args.json,
            text=f"sample {event.sample_id} {event.event} to {event.to_holder}",
        )
    if verb == "custody-list":
        return emit_list(
            custody_history(store, args.sample_id),
            args,
            ["occurred_on", "event", "from_holder", "to_holder"],
            "no custody events",
        )
    if verb == "sample-collect":
        sample = collect_sample(
            store,
            actor=args.actor,
            project_slug=args.project,
            sample_type=args.sample_type,
            collected_on=parse_date(args.collected_on, field="collected-on"),
            collected_by=args.collected_by,
            quantity_milli=args.quantity_milli,
            unit=args.unit,
            patient_code=args.patient,
            storage_location=args.storage_location,
        )
        return emit_record(
            sample,
            as_json=args.json,
            text=f"sample {sample.id} {sample.sample_type} {sample.status}",
        )
    if verb == "sample-list":
        return emit_list(
            list_samples(
                store,
                project_slug=args.project,
                status=args.status,
                patient_code=args.patient,
            ),
            args,
            ["id", "project_slug", "sample_type", "collected_on", "status"],
            "no samples",
        )
    if verb == "project-status":
        project = change_project_status(
            store,
            actor=args.actor,
            slug=args.slug,
            new_status=args.to,
            on=parse_optional_date(args.on, field="on"),
        )
        return emit_record(project, as_json=args.json, text=f"{project.slug} {project.status}")
    project = get_project(store, args.slug, as_of=parse_as_of(args))
    return emit_record(
        project,
        as_json=args.json,
        text=f"{project.slug} {project.status} ethics {project.ethics_validity}",
    )
