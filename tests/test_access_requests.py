"""Access requests."""

from datetime import date

from helpers_access import make_profile
from rookery.access_requests import change_request_status, list_requests, request_document
from rookery.store import Store


def test_request_fulfilment_flow(store: Store) -> None:
    profile = make_profile(store)
    request = request_document(
        store,
        actor="ada",
        profile_slug=profile.slug,
        document="Annual report",
        requested_on=date(2027, 3, 1),
        due_on=date(2027, 3, 15),
    )
    assert request.preferred_format == "large-print"
    change_request_status(store, actor="ada", request_id=request.id, new_status="in-progress")
    done = change_request_status(
        store,
        actor="ada",
        request_id=request.id,
        new_status="fulfilled",
        fulfilled_on=date(2027, 3, 10),
    )
    assert done.fulfilled_on == "2027-03-10"
    assert done.status == "fulfilled" and done.due_on == "2027-03-15"
    assert done.profile_slug == profile.slug and done.document == "Annual report"
    rows = list_requests(store, profile_slug=profile.slug)
    assert len(rows) == 1 and rows[0].preferred_format == "large-print"
