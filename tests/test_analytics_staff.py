from datetime import datetime, timedelta, timezone

from helpers import make_person
from rookery.analytics_staff import staff_hours_by_role
from rookery.shifts import cancel_shift, schedule_shift
from rookery.store import Store

START = datetime(2026, 12, 20, 8, tzinfo=timezone.utc)


def test_staff_hours_by_role(store: Store) -> None:
    make_person(store)
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")
    schedule_shift(
        store,
        actor="ada",
        person_slug="vera-vet",
        role="vet",
        starts_at=START,
        ends_at=START + timedelta(hours=6),
    )
    schedule_shift(
        store,
        actor="ada",
        person_slug="kim-keeper",
        role="keeper",
        starts_at=START,
        ends_at=START + timedelta(hours=4),
    )
    cancelled = schedule_shift(
        store,
        actor="ada",
        person_slug="kim-keeper",
        role="keeper",
        starts_at=START + timedelta(days=1),
        ends_at=START + timedelta(days=1, hours=4),
    )
    cancel_shift(store, actor="ada", shift_id=cancelled.id, reason="sick")
    rows = staff_hours_by_role(store)
    assert [(row.role, row.minutes, row.share_bp) for row in rows] == [
        ("vet", 360, 6000),
        ("keeper", 240, 4000),
    ]
    assert rows[0].hours_milli == 6000
