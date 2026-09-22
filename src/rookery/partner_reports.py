"""Partner counts by kind for partnership reviews."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class PartnerKindCount(DictRecord):
    kind: str
    partners: int
    active: int
    paused: int
    ended: int


def partners_by_kind(store: Store) -> list[PartnerKindCount]:
    return list_records(
        store.connection,
        PartnerKindCount,
        "SELECT kind, COUNT(*) AS partners,"
        " SUM(status = 'active') AS active,"
        " SUM(status = 'paused') AS paused,"
        " SUM(status = 'ended') AS ended"
        " FROM partner_orgs GROUP BY kind"
        " ORDER BY partners DESC, kind",
    )
