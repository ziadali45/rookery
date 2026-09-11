"""Partner counts by kind for partnership reviews."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class PartnerKindCount(DictRecord):
    kind: str
    partners: int
    active: int
    paused: int
    ended: int


@dataclass(frozen=True)
class PartnerAgreementCount(DictRecord):
    partner_slug: str
    mous: int
    current_protocols: int
    referrals: int


def partner_agreement_counts(store: Store) -> list[PartnerAgreementCount]:
    """Agreement footprint per partner, including quiet partners."""
    return list_records(
        store.connection,
        PartnerAgreementCount,
        "SELECT partner_orgs.slug AS partner_slug,"
        " (SELECT COUNT(*) FROM partner_mous"
        "  WHERE partner_mous.partner_id = partner_orgs.id) AS mous,"
        " (SELECT COUNT(*) FROM shared_protocols"
        "  WHERE shared_protocols.partner_id = partner_orgs.id"
        "  AND shared_protocols.status = 'current') AS current_protocols,"
        " (SELECT COUNT(*) FROM partner_referrals"
        "  WHERE partner_referrals.partner_id = partner_orgs.id) AS referrals"
        " FROM partner_orgs"
        " ORDER BY referrals DESC, mous DESC, partner_orgs.slug",
    )


@dataclass(frozen=True)
class PartnerLoad(DictRecord):
    partner_slug: str
    status: str
    pending_referrals: int
    active_mous: int
    current_protocols: int


def partner_load(store: Store) -> list[PartnerLoad]:
    """Live workload per partner: what still needs attention."""
    return list_records(
        store.connection,
        PartnerLoad,
        "SELECT partner_orgs.slug AS partner_slug, partner_orgs.status,"
        " (SELECT COUNT(*) FROM partner_referrals"
        "  WHERE partner_referrals.partner_id = partner_orgs.id"
        "  AND partner_referrals.status = 'pending')"
        " AS pending_referrals,"
        " (SELECT COUNT(*) FROM partner_mous"
        "  WHERE partner_mous.partner_id = partner_orgs.id"
        "  AND partner_mous.status = 'active') AS active_mous,"
        " (SELECT COUNT(*) FROM shared_protocols"
        "  WHERE shared_protocols.partner_id = partner_orgs.id"
        "  AND shared_protocols.status = 'current')"
        " AS current_protocols"
        " FROM partner_orgs"
        " ORDER BY pending_referrals DESC, active_mous DESC,"
        " partner_orgs.slug",
    )


def partners_by_kind(store: Store) -> list[PartnerKindCount]:
    return list_records(
        store.connection,
        PartnerKindCount,
        "SELECT kind, COUNT(*) AS partners,"
        " SUM(status = 'active') AS active,"
        " SUM(status = 'paused') AS paused,"
        " SUM(status = 'ended') AS ended"
        " FROM partner_orgs GROUP BY kind"
        " ORDER BY partners DESC, kind",
    )
