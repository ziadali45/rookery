from datetime import date

from rookery.analytics_donations import donation_conversion
from rookery.donations import record_donation
from rookery.donors import create_donor
from rookery.store import Store


def test_donation_conversion(store: Store) -> None:
    create_donor(store, actor="ada", name="Jo Giver")
    create_donor(store, actor="ada", name="Sam Quiet")
    for receipt, amount in (("rcpt-1", 3000), ("rcpt-2", 1000)):
        record_donation(
            store,
            actor="ada",
            receipt_code=receipt,
            amount_cents=amount,
            method="card",
            donated_on=date(2026, 12, 5),
            donor_slug="jo-giver",
        )
    record_donation(
        store,
        actor="ada",
        receipt_code="rcpt-3",
        amount_cents=1000,
        method="cash",
        donated_on=date(2026, 12, 6),
    )
    result = donation_conversion(store)
    assert result.registered_donors == 2
    assert result.giving_donors == 1
    assert result.conversion_bp == 5000
    assert result.repeat_rate_bp == 10000
    assert result.anonymous_share_bp == 2000
    empty = donation_conversion(store, start=date(2027, 1, 1))
    assert empty.giving_donors == 0
    assert empty.repeat_rate_bp is None
