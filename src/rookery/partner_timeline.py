"""One chronological view of a partnership's agreements and flow."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.partner_orgs import get_partner
from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import require_positive_int


@dataclass(frozen=True)
class PartnerEvent(DictRecord):
    occurred_on: str
    kind: str
    detail: str


def partner_timeline(store: Store, partner_slug: str, *, limit: int = 100) -> list[PartnerEvent]:
    get_partner(store, partner_slug)
    require_positive_int(limit, field="limit")
    return list_records(
        store.connection,
        PartnerEvent,
        "SELECT occurred_on, kind, detail FROM ("
        " SELECT partner_mous.starts_on AS occurred_on, 'mou' AS kind,"
        "  partner_mous.title || ' until ' || partner_mous.ends_on"
        "  || ' ' || partner_mous.status AS detail"
        " FROM partner_mous JOIN partner_orgs"
        "  ON partner_orgs.id = partner_mous.partner_id"
        " WHERE partner_orgs.slug = ?"
        " UNION ALL"
        " SELECT partner_referrals.referred_on,"
        "  'referral-' || partner_referrals.direction,"
        "  partner_referrals.reason || ' ' || partner_referrals.status"
        " FROM partner_referrals JOIN partner_orgs"
        "  ON partner_orgs.id = partner_referrals.partner_id"
        " WHERE partner_orgs.slug = ?"
        " UNION ALL"
        " SELECT shared_protocols.agreed_on, 'protocol',"
        "  shared_protocols.title || ' v' || shared_protocols.version"
        "  || ' ' || shared_protocols.status"
        " FROM shared_protocols JOIN partner_orgs"
        "  ON partner_orgs.id = shared_protocols.partner_id"
        " WHERE partner_orgs.slug = ?"
        ") ORDER BY occurred_on DESC, kind LIMIT ?",
        (partner_slug, partner_slug, partner_slug, limit),
    )
