"""SlugEntity declaration guards and read behaviour."""

from __future__ import annotations

import pytest

from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.membership_tiers import TIERS, MembershipTier, create_tier
from rookery.slug_entities import SlugEntity
from rookery.store import Store


def test_unknown_table_is_refused_at_declaration() -> None:
    with pytest.raises(InvalidInputError, match="unknown table"):
        SlugEntity(
            table="membership_tiers; DROP TABLE patients",
            label="tier",
            entity="tier",
            record_type=MembershipTier,
        )


def test_unlisted_order_clause_is_refused_at_declaration() -> None:
    with pytest.raises(InvalidInputError, match="cannot order"):
        SlugEntity(
            table="membership_tiers",
            label="tier",
            entity="tier",
            record_type=MembershipTier,
            order_by="price_cents; DELETE FROM patients",
        )


def test_get_list_and_require_share_the_labelled_refusal(store: Store) -> None:
    create_tier(store, actor="ada", name="Patron", price_cents=5000, duration_days=365)
    create_tier(store, actor="ada", name="Friend", price_cents=1200, duration_days=365)
    assert TIERS.get(store, "patron").price_cents == 5000
    assert [tier.slug for tier in TIERS.list(store)] == ["friend", "patron"]
    with store.transaction() as conn:
        assert TIERS.require_id(conn, "friend") == TIERS.get(store, "friend").id
    with pytest.raises(NotFoundError, match="no such membership tier: ghost"):
        TIERS.get(store, "ghost")


def test_create_audits_once_and_refuses_a_taken_slug(store: Store) -> None:
    values = {
        "slug": "patron",
        "name": "Patron",
        "price_cents": 5000,
        "duration_days": 365,
        "benefits": "",
    }
    created = TIERS.create(store, actor="ada", slug="patron", values=values)
    assert created.slug == "patron"
    rows = store.connection.execute(
        "SELECT actor, action, entity FROM audit_log WHERE entity_id = 'patron'"
    ).fetchall()
    assert [(row["actor"], row["action"], row["entity"]) for row in rows] == [
        ("ada", "create", "membership_tier")
    ]
    with pytest.raises(ConflictError, match="membership tier already exists: patron"):
        TIERS.create(store, actor="ada", slug="patron", values=values)


def test_create_row_inserts_without_read_back(store: Store) -> None:
    TIERS.create_row(
        store,
        actor="ada",
        slug="friend",
        values={
            "slug": "friend",
            "name": "Friend",
            "price_cents": 1200,
            "duration_days": 365,
            "benefits": "",
        },
    )
    assert TIERS.get(store, "friend").price_cents == 1200


def test_create_named_derives_slug_and_refuses_blank_actor(store: Store) -> None:
    created = TIERS.create_named(
        store,
        actor="ada",
        name="  Patron Circle ",
        values={"price_cents": 5000, "duration_days": 365, "benefits": ""},
    )
    assert (created.slug, created.name) == ("patron-circle", "Patron Circle")
    with pytest.raises(InvalidInputError):
        TIERS.create_named(
            store,
            actor=" ",
            name="Friend",
            values={"price_cents": 1, "duration_days": 1, "benefits": ""},
        )


def test_list_filtered_refuses_unlisted_columns(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="cannot filter membership_tiers by 'slug'"):
        TIERS.list_filtered(store, slug="patron")
    assert TIERS.list_filtered(store) == []
