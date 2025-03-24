"""Housing stays: when each patient occupied which enclosure.

Contact tracing needs cohabitation windows, not just today's
occupants, so every house/move/unhouse closes and opens stay rows
inside the same transaction as the assignment itself. Stays that
predate this table were backfilled from admission, a precautionary
lower bound: traced contacts are candidates for review.
"""

from __future__ import annotations

import sqlite3

from rookery.store import insert_row


def open_stay(conn: sqlite3.Connection, *, patient_id: int, enclosure_id: int, stamp: str) -> None:
    insert_row(
        conn,
        "housing_stays",
        {
            "patient_id": patient_id,
            "enclosure_id": enclosure_id,
            "starts_at": stamp,
            "ends_at": None,
            "created_at": stamp,
        },
    )


def close_stay(conn: sqlite3.Connection, *, patient_id: int, stamp: str) -> None:
    conn.execute(
        "UPDATE housing_stays SET ends_at = ? WHERE patient_id = ? AND ends_at IS NULL",
        (stamp, patient_id),
    )
