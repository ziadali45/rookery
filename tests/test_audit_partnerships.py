from datetime import date

from helpers_partnerships import make_mou, make_protocol, make_referral
from rookery.audit import list_audit
from rookery.partner_mous import renew_mou
from rookery.store import Store


def test_partnership_mutations_are_audited(store: Store) -> None:
    mou = make_mou(store)
    make_referral(store)
    make_protocol(store)
    renew_mou(store, actor="ada", mou_id=mou.id, new_ends_on=date(2027, 12, 31))
    actions = {entry.action for entry in list_audit(store, actor="ada")}
    assert {
        "partner:mou",
        "partner:mou-renew",
        "partner:referral-out",
        "partner:protocol",
    } <= actions
