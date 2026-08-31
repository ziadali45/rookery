from helpers_partnerships import make_mou, make_referral
from rookery.exchange import export_bundle, group_tables, import_bundle
from rookery.partner_orgs import list_partners
from rookery.store import Store


def test_partnerships_group_round_trip(store: Store) -> None:
    make_mou(store)
    make_referral(store)
    assert group_tables("partnerships")[0] == "partner_orgs"
    bundle = export_bundle(store, group="all")
    target = Store.in_memory()
    import_bundle(target, bundle, actor="ada")
    assert [row.slug for row in list_partners(target)] == ["riverside-rescue"]
