"""Shift coverage: is a window staffed well enough to run the centre?

The stated minimum for any operating window is two keepers (feeding and
cleaning cannot wait), one veterinary clinician (vet or vet-nurse, for
medication and emergencies), and one coordinator (admissions and the
phone). Coverage counts distinct people scheduled in each role over the
window; a person double-booked into two roles still counts once per
role they actually fill, never twice in the same role.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime

from rookery.errors import InvalidInputError
from rookery.store import Store
from rookery.validation import format_timestamp

REQUIRED_KEEPERS = 2
REQUIRED_CLINICIANS = 1
REQUIRED_COORDINATORS = 1


@dataclass(frozen=True)
class CoverageReport:
    starts_at: str
    ends_at: str
    keepers: int
    clinicians: int
    coordinators: int
    volunteers: int
    required_keepers: int
    required_clinicians: int
    required_coordinators: int
    understaffed_roles: tuple[str, ...]

    @property
    def is_understaffed(self) -> bool:
        return bool(self.understaffed_roles)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def coverage_report(store: Store, *, starts_at: datetime, ends_at: datetime) -> CoverageReport:
    start_stamp = format_timestamp(starts_at)
    end_stamp = format_timestamp(ends_at)
    if ends_at <= starts_at:
        raise InvalidInputError(f"ends_at {end_stamp} must be after starts_at {start_stamp}")
    row = store.connection.execute(
        "SELECT"
        " COUNT(DISTINCT CASE WHEN role = 'keeper' THEN person_id END) AS keepers,"
        " COUNT(DISTINCT CASE WHEN role IN ('vet', 'vet-nurse')"
        "       THEN person_id END) AS clinicians,"
        " COUNT(DISTINCT CASE WHEN role = 'coordinator' THEN person_id END)"
        "       AS coordinators,"
        " COUNT(DISTINCT CASE WHEN role = 'volunteer' THEN person_id END)"
        "       AS volunteers"
        " FROM shifts"
        " WHERE status = 'scheduled' AND starts_at < ? AND ends_at > ?",
        (end_stamp, start_stamp),
    ).fetchone()
    keepers = int(row["keepers"])
    clinicians = int(row["clinicians"])
    coordinators = int(row["coordinators"])
    volunteers = int(row["volunteers"])
    understaffed: list[str] = []
    if keepers < REQUIRED_KEEPERS:
        understaffed.append("keeper")
    if clinicians < REQUIRED_CLINICIANS:
        understaffed.append("clinician")
    if coordinators < REQUIRED_COORDINATORS:
        understaffed.append("coordinator")
    return CoverageReport(
        starts_at=start_stamp,
        ends_at=end_stamp,
        keepers=keepers,
        clinicians=clinicians,
        coordinators=coordinators,
        volunteers=volunteers,
        required_keepers=REQUIRED_KEEPERS,
        required_clinicians=REQUIRED_CLINICIANS,
        required_coordinators=REQUIRED_COORDINATORS,
        understaffed_roles=tuple(understaffed),
    )
