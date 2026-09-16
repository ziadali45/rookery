"""Behaviour observations against a fixed ethogram.

Each code carries welfare points: positive behaviours (feeding,
preening, exploring) score up, stress indicators (pacing, feather
plucking, aggression) score down. The welfare score is derived from
observations, weighted by session duration, never stored.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import InvalidInputError
from rookery.patient_refs import require_open_patient, require_patient_id
from rookery.people import require_active_person
from rookery.records import DictRecord, list_records, row_record
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    format_timestamp,
    parse_timestamp,
    require_actor,
    require_choice,
    require_not_future_timestamp,
    require_range,
)

ETHOGRAM = {
    "feeding": 3,
    "preening": 2,
    "exploring": 3,
    "resting": 1,
    "socialising": 2,
    "calling": 0,
    "hiding": -2,
    "pacing": -3,
    "feather-plucking": -4,
    "aggression": -3,
    "lethargy": -4,
}
OBSERVER_ROLES = frozenset({"vet", "vet-nurse", "keeper", "volunteer"})
_POINTS = ", ".join(f"('{code}', {points})" for code, points in ETHOGRAM.items())
_SELECT = (
    "SELECT behaviour_observations.*, patients.code AS patient_code,"
    " people.slug AS observer_slug, points.welfare_points AS welfare_points"
    " FROM behaviour_observations"
    " JOIN patients ON patients.id = behaviour_observations.patient_id"
    " JOIN people ON people.id = behaviour_observations.observer_id"
    f" JOIN (SELECT column1 AS code, column2 AS welfare_points FROM (VALUES {_POINTS})) points"
    " ON points.code = behaviour_observations.code"
)


@dataclass(frozen=True)
class BehaviourObservation(DictRecord):
    id: int
    patient_code: str
    observer_slug: str
    observed_at: str
    duration_minutes: int
    code: str
    welfare_points: int
    note: str
    created_at: str


def record_observation(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    observer_slug: str,
    observed_at: datetime,
    duration_minutes: int,
    code: str,
    note: str = "",
    now: datetime | None = None,
) -> BehaviourObservation:
    actor = require_actor(actor)
    require_choice(code, tuple(ETHOGRAM), field="code")
    require_range(duration_minutes, field="duration_minutes", low=1, high=480)
    moment = current_moment(now)
    observed_stamp = require_not_future_timestamp(observed_at, moment, field="observed_at")
    with store.transaction() as conn:
        patient = require_open_patient(conn, patient_code)
        admitted = parse_timestamp(str(patient["admitted_at"]), field="admitted_at")
        if observed_at < admitted:
            raise InvalidInputError(f"observed_at {observed_stamp} is before admission")
        observer = require_active_person(
            conn, observer_slug, roles=OBSERVER_ROLES, label="observer"
        )
        observation_id = insert_row(
            conn,
            "behaviour_observations",
            {
                "patient_id": int(patient["id"]),
                "observer_id": int(observer["id"]),
                "observed_at": observed_stamp,
                "duration_minutes": duration_minutes,
                "code": code,
                "note": note.strip(),
                "created_at": format_timestamp(moment),
            },
        )
        store.audit(
            actor=actor,
            action="observe",
            entity="patient",
            entity_id=patient_code,
            detail=code,
            now=now,
        )
    row = store.connection.execute(
        f"{_SELECT} WHERE behaviour_observations.id = ?", (observation_id,)
    ).fetchone()
    return row_record(BehaviourObservation, row)


@dataclass(frozen=True)
class WelfareSummary(DictRecord):
    patient_code: str
    observations: int
    total_minutes: int
    weighted_points: int
    score_milli: int | None
    band: str


def welfare_summary(store: Store, patient_code: str) -> WelfareSummary:
    """Duration-weighted mean welfare points; unknown with no data."""
    require_patient_id(store, patient_code)
    row = store.connection.execute(
        "SELECT COUNT(*) AS observations,"
        " COALESCE(SUM(behaviour_observations.duration_minutes), 0) AS total_minutes,"
        " COALESCE(SUM(points.welfare_points"
        "   * behaviour_observations.duration_minutes), 0) AS weighted_points"
        " FROM behaviour_observations"
        " JOIN patients ON patients.id = behaviour_observations.patient_id"
        f" JOIN (SELECT column1 AS code, column2 AS welfare_points"
        f" FROM (VALUES {_POINTS})) points"
        " ON points.code = behaviour_observations.code"
        " WHERE patients.code = ?",
        (patient_code,),
    ).fetchone()
    minutes = int(row["total_minutes"])
    weighted = int(row["weighted_points"])
    score = (weighted * 1000) // minutes if minutes else None
    band = (
        "unknown"
        if score is None
        else ("good" if score >= 1000 else "mixed" if score >= -1000 else "poor")
    )
    return WelfareSummary(
        patient_code=patient_code,
        observations=int(row["observations"]),
        total_minutes=minutes,
        weighted_points=weighted,
        score_milli=score,
        band=band,
    )


def list_observations(store: Store, patient_code: str) -> list[BehaviourObservation]:
    require_patient_id(store, patient_code)
    return list_records(
        store.connection,
        BehaviourObservation,
        f"{_SELECT} WHERE patients.code = ?"
        " ORDER BY behaviour_observations.observed_at, behaviour_observations.id",
        (patient_code,),
    )
