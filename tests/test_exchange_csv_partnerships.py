from helpers_partnerships import make_referral
from rookery.exchange_csv import export_csv
from rookery.store import Store


def test_partnership_csv_exports(store: Store) -> None:
    make_referral(store)
    partners = export_csv(store, kind="partners").splitlines()
    assert partners[1].startswith("riverside-rescue,Riverside Rescue,rescue-centre")
    referrals = export_csv(store, kind="referrals").splitlines()
    assert referrals[1].startswith("riverside-rescue,out,red-kite,pending,2026-06-01")
