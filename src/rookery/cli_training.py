"""Training commands: courses, sessions, enrolment, attendance."""

from __future__ import annotations

import argparse

from rookery.cli_common import add_command, add_group, add_period, add_status_filter, parse_period
from rookery.enrolments import cancel_enrolment, enrol, list_enrolments
from rookery.errors import InvalidInputError
from rookery.people import QUALIFICATION_KINDS
from rookery.render import emit_record, emit_records
from rookery.store import Store
from rookery.training import (
    SESSION_STATUSES,
    create_course,
    get_session,
    list_courses,
    list_sessions,
    schedule_session,
)
from rookery.training_completion import cancel_session, complete_session
from rookery.validation import parse_date, parse_timestamp
from rookery.volunteer_hours import log_volunteer_hours, volunteer_recognition


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    course = add_group(commands, "course", "training courses")
    create = add_command(course, "create", "create a course", actor=True)
    create.add_argument("--title", required=True)
    create.add_argument("--description", default="")
    create.add_argument("--qualification", choices=QUALIFICATION_KINDS, default=None)
    create.add_argument("--validity-days", type=int, default=None)
    add_command(course, "list", "list courses")

    session = add_group(commands, "session", "course sessions")
    schedule = add_command(session, "schedule", "schedule a session", actor=True)
    schedule.add_argument("code")
    schedule.add_argument("--course", required=True)
    schedule.add_argument("--trainer", required=True)
    schedule.add_argument("--starts-at", required=True, help="ISO timestamp with offset")
    schedule.add_argument("--ends-at", required=True, help="ISO timestamp with offset")
    schedule.add_argument("--capacity", required=True, type=int)
    schedule.add_argument("--location", default="")
    listing = add_command(session, "list", "list sessions")
    listing.add_argument("--course", default=None)
    add_status_filter(listing, SESSION_STATUSES)
    show = add_command(session, "show", "show one session")
    show.add_argument("code")
    cancel = add_command(session, "cancel", "cancel a session", actor=True)
    cancel.add_argument("code")
    cancel.add_argument("--reason", required=True)
    complete = add_command(session, "complete", "complete with attendance", actor=True)
    complete.add_argument("code")
    complete.add_argument("--present", action="append", default=[], dest="present")
    complete.add_argument("--absent", action="append", default=[], dest="absent")

    enrol_group = add_group(commands, "enrol", "session enrolment")
    add = add_command(enrol_group, "add", "enrol a learner", actor=True)
    add.add_argument("session")
    add.add_argument("--person", required=True)
    drop = add_command(enrol_group, "cancel", "cancel an enrolment", actor=True)
    drop.add_argument("session")
    drop.add_argument("--person", required=True)
    enrol_list = add_command(enrol_group, "list", "list enrolments")
    enrol_list.add_argument("session")

    volunteer = add_group(commands, "volunteer", "volunteer hours")
    log = add_command(volunteer, "log", "log volunteer hours", actor=True)
    log.add_argument("--person", required=True)
    log.add_argument("--on", required=True, help="YYYY-MM-DD")
    log.add_argument("--minutes", required=True, type=int)
    log.add_argument("--activity", required=True)
    recognition = add_command(volunteer, "recognition", "hours and thresholds")
    add_period(recognition)


def run(store: Store, args: argparse.Namespace) -> int:
    if args.command == "course":
        return _run_course(store, args)
    if args.command == "session":
        return _run_session(store, args)
    if args.command == "enrol":
        return _run_enrol(store, args)
    return _run_volunteer(store, args)


def _run_course(store: Store, args: argparse.Namespace) -> int:
    if args.course_command == "create":
        record = create_course(
            store,
            actor=args.actor,
            title=args.title,
            description=args.description,
            qualification_kind=args.qualification,
            validity_days=args.validity_days,
        )
        return emit_record(record, as_json=args.json, text=f"course {record.slug} created")
    return emit_records(
        list_courses(store),
        as_json=args.json,
        columns=["slug", "title", "qualification_kind", "validity_days"],
        empty_text="no courses",
    )


def _run_session(store: Store, args: argparse.Namespace) -> int:
    verb = args.session_command
    if verb == "schedule":
        record = schedule_session(
            store,
            actor=args.actor,
            code=args.code,
            course_slug=args.course,
            trainer_slug=args.trainer,
            starts_at=parse_timestamp(args.starts_at, field="starts_at"),
            ends_at=parse_timestamp(args.ends_at, field="ends_at"),
            capacity=args.capacity,
            location=args.location,
        )
        return emit_record(record, as_json=args.json, text=f"session {record.code} scheduled")
    if verb == "list":
        return emit_records(
            list_sessions(store, course_slug=args.course, status=args.status),
            as_json=args.json,
            columns=["code", "course_slug", "trainer_slug", "starts_at", "capacity", "status"],
            empty_text="no sessions",
        )
    if verb == "cancel":
        record = cancel_session(store, actor=args.actor, session_code=args.code, reason=args.reason)
        return emit_record(record, as_json=args.json, text=f"session {record.code} cancelled")
    if verb == "complete":
        overlap = sorted(set(args.present) & set(args.absent))
        if overlap:
            raise InvalidInputError(f"marked both present and absent: {', '.join(overlap)}")
        attendance = {slug: True for slug in args.present}
        attendance.update({slug: False for slug in args.absent})
        result = complete_session(
            store, actor=args.actor, session_code=args.code, attendance=attendance
        )
        text = (
            f"session {result.session_code} completed: {result.present} present, "
            f"{result.qualifications_granted} qualification(s) granted"
        )
        return emit_record(result, as_json=args.json, text=text)
    record = get_session(store, args.code)
    return emit_record(record, as_json=args.json, text=f"session {record.code}: {record.status}")


def _run_enrol(store: Store, args: argparse.Namespace) -> int:
    if args.enrol_command == "list":
        return emit_records(
            list_enrolments(store, args.session),
            as_json=args.json,
            columns=["person_slug", "status", "enrolled_at"],
            empty_text="no enrolments",
        )
    if args.enrol_command == "cancel":
        record = cancel_enrolment(
            store, actor=args.actor, session_code=args.session, person_slug=args.person
        )
    else:
        record = enrol(store, actor=args.actor, session_code=args.session, person_slug=args.person)
    text = f"{record.person_slug} {record.status} in {record.session_code}"
    return emit_record(record, as_json=args.json, text=text)


def _run_volunteer(store: Store, args: argparse.Namespace) -> int:
    if args.volunteer_command == "log":
        record = log_volunteer_hours(
            store,
            actor=args.actor,
            person_slug=args.person,
            worked_on=parse_date(args.on, field="on"),
            minutes=args.minutes,
            activity=args.activity,
        )
        text = f"{record.person_slug}: {record.minutes} minutes on {record.worked_on}"
        return emit_record(record, as_json=args.json, text=text)
    start, end = parse_period(args)
    return emit_records(
        volunteer_recognition(store, start=start, end=end),
        as_json=args.json,
        columns=[
            "person_slug",
            "total_minutes",
            "total_hours",
            "threshold_hours",
            "next_threshold_hours",
        ],
        empty_text="no volunteer hours",
    )
