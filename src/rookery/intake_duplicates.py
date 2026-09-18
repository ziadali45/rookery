"""Possible-duplicate detection for intake reports.

Two finders often report the same animal. Detection is a warning
surface, never a silent merge: candidates share a species (known or
guessed), a normalised found location, and a found-time window, and
a person decides by marking the duplicate explicitly.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from rookery.errors import ConflictError, NotFoundError, StateTransitionError
from rookery.intake import OPEN_INTAKE_STATUSES, IntakeReport, get_intake_report
from rookery.records import row_record
from rookery.store import Store
from rookery.validation import format_timestamp, require_actor, require_positive_int, stamp_now

DEFAULT_DUPLICATE_WINDOW_DAYS = 3


def _normalised(text: str) -> str:
    return " ".join(text.strip().lower().split())


def find_possible_duplicates(
    store: Store, code: str, *, window_days: int = DEFAULT_DUPLICATE_WINDOW_DAYS
) -> list[IntakeReport]:
    require_positive_int(window_days, field="window_days")
    report = get_intake_report(store, code)
    found = datetime.fromisoformat(report.found_at.replace("Z", "+00:00"))
    start = format_timestamp(found - timedelta(days=window_days))
    end = format_timestamp(found + timedelta(days=window_days))
    placeholders = ", ".join("?" for _ in OPEN_INTAKE_STATUSES)
    rows = store.connection.execute(
        "SELECT intake_reports.*, species.slug AS species_slug,"
        " patients.code AS patient_code, dup.code AS duplicate_of_code"
        " FROM intake_reports"
        " LEFT JOIN species ON species.id = intake_reports.species_id"
        " LEFT JOIN patients ON patients.id = intake_reports.patient_id"
        " LEFT JOIN intake_reports dup ON dup.id = intake_reports.duplicate_of_id"
        f" WHERE intake_reports.status IN ({placeholders})"
        " AND intake_reports.code != ?"
        " AND intake_reports.found_at BETWEEN ? AND ?"
        " ORDER BY intake_reports.found_at, intake_reports.id",
        (*OPEN_INTAKE_STATUSES, code, start, end),
    ).fetchall()
    location = _normalised(report.found_location)
    guess = _normalised(report.species_guess)
    matches = []
    for row in rows:
        candidate = row_record(IntakeReport, row)
        same_species = (
            report.species_slug is not None and candidate.species_slug == report.species_slug
        ) or (guess != "" and _normalised(candidate.species_guess) == guess)
        if same_species and _normalised(candidate.found_location) == location:
            matches.append(candidate)
    return matches


def mark_duplicate(
    store: Store, *, actor: str, code: str, duplicate_of: str, now: datetime | None = None
) -> IntakeReport:
    actor = require_actor(actor)
    if code == duplicate_of:
        raise ConflictError(f"intake report {code} cannot duplicate itself")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        rows = {
            str(row["code"]): row
            for row in conn.execute(
                "SELECT code, status FROM intake_reports WHERE code IN (?, ?)",
                (code, duplicate_of),
            )
        }
        for wanted in (code, duplicate_of):
            if wanted not in rows:
                raise NotFoundError(f"no such intake report: {wanted}")
        if str(rows[code]["status"]) not in OPEN_INTAKE_STATUSES:
            raise StateTransitionError(f"intake report {code} is not open")
        if str(rows[duplicate_of]["status"]) not in OPEN_INTAKE_STATUSES:
            raise StateTransitionError(f"intake report {duplicate_of} is not open")
        conn.execute(
            "UPDATE intake_reports SET status = 'closed', closed_at = ?,"
            " duplicate_of_id = (SELECT id FROM intake_reports WHERE code = ?),"
            " updated_at = ? WHERE code = ?",
            (stamp, duplicate_of, stamp, code),
        )
        store.audit(
            actor=actor,
            action="duplicate",
            entity="intake",
            entity_id=code,
            detail=f"duplicate of {duplicate_of}",
            now=now,
        )
    return get_intake_report(store, code)
