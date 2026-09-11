"""Per-channel health: acceptance share and unresolved errors."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import basis_points


@dataclass(frozen=True)
class ChannelHealth(DictRecord):
    slug: str
    status: str
    files: int
    accepted: int
    rejected: int
    errors_unresolved: int
    acceptance_bp: int | None


def channel_health(store: Store) -> list[ChannelHealth]:
    rows = list_records(
        store.connection,
        ChannelHealth,
        "SELECT drop_channels.slug, drop_channels.status,"
        " COUNT(drop_files.id) AS files,"
        " COALESCE(SUM(drop_files.status IN ('accepted', 'processed')), 0) AS accepted,"
        " COALESCE(SUM(drop_files.status = 'rejected'), 0) AS rejected,"
        " (SELECT COUNT(*) FROM drop_file_errors"
        "   JOIN drop_files f ON f.id = drop_file_errors.file_id"
        "   WHERE f.channel_id = drop_channels.id AND drop_file_errors.resolved = 0)"
        "  AS errors_unresolved,"
        " NULL AS acceptance_bp"
        " FROM drop_channels"
        " LEFT JOIN drop_files ON drop_files.channel_id = drop_channels.id"
        " GROUP BY drop_channels.id ORDER BY drop_channels.slug",
    )
    return [
        ChannelHealth(
            slug=row.slug,
            status=row.status,
            files=row.files,
            accepted=row.accepted,
            rejected=row.rejected,
            errors_unresolved=row.errors_unresolved,
            acceptance_bp=basis_points(row.accepted, row.accepted + row.rejected),
        )
        for row in rows
    ]
