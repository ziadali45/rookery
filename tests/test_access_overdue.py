"""Overdue access requests."""

from datetime import date

from helpers_access import make_profile
from rookery.access_overdue import overdue_requests
from rookery.access_requests import request_document
from rookery.store import Store


def test_overdue_days(store: Store) -> None:
    profile = make_profile(store)
    request_document(
        store,
        actor="ada",
        profile_slug=profile.slug,
        document="Annual report",
        requested_on=date(2027, 3, 1),
        due_on=date(2027, 3, 15),
    )
    rows = overdue_requests(store, as_of=date(2027, 3, 20))
    assert [(row.document, row.days_overdue) for row in rows] == [("Annual report", 5)]
