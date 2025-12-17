"""SQL identifier allowlists stay closed: caller text never reaches SQL."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from rookery.errors import InvalidInputError
from rookery.exchange import GROUPS, group_tables
from rookery.membership_tiers import TIERS
from rookery.records import DictRecord, get_by_key, list_filtered
from rookery.schema_tables import TABLES
from rookery.store import Store, insert_row, require_key_free
from rookery.transitions import transition_slug_status


@dataclass(frozen=True)
class _Row(DictRecord):
    id: int


def test_exchange_groups_only_name_allowlisted_tables() -> None:
    grouped = [table for tables in GROUPS.values() for table in tables]
    assert set(grouped) <= set(TABLES)
    assert len(grouped) == len(set(grouped))
    assert group_tables("all") == TABLES


def test_record_key_lookup_refuses_unlisted_identifiers(store: Store) -> None:
    with pytest.raises(ValueError, match="unlisted key"):
        get_by_key(
            store.connection,
            _Row,
            "SELECT id FROM donors",
            table="donors; DROP TABLE donors",
            column="slug",
            label="donor",
            key="ada",
        )
    with pytest.raises(ValueError, match="unlisted key"):
        get_by_key(
            store.connection,
            _Row,
            "SELECT id FROM donors",
            table="donors",
            column="slug = 'ada' OR 1=1 --",
            label="donor",
            key="ada",
        )


def test_filtered_list_refuses_unlisted_shapes(store: Store) -> None:
    with pytest.raises(ValueError, match="unlisted filter shape"):
        list_filtered(
            store.connection,
            _Row,
            "SELECT id FROM donors",
            filters={"slug; DROP TABLE donors": "ada"},
            order_by="id",
        )
    with pytest.raises(ValueError, match="unlisted filter shape"):
        list_filtered(
            store.connection,
            _Row,
            "SELECT id FROM donors",
            filters={"slug": "ada"},
            order_by="id; DROP TABLE donors",
        )


def test_slug_filter_and_insert_guards_refuse_caller_identifiers(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="cannot filter"):
        TIERS.list_filtered(store, **{"price_cents; DROP TABLE donors": "1"})
    with store.transaction() as conn, pytest.raises(InvalidInputError, match="unknown table"):
        insert_row(conn, "donors; DROP TABLE donors", {"slug": "ada"})
    with store.transaction() as conn, pytest.raises(InvalidInputError, match="cannot key-check"):
        require_key_free(conn, "donors", "slug; DROP TABLE donors", "ada", label="donor")


def test_transition_refuses_unlisted_table(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="unknown table"):
        transition_slug_status(
            store,
            table="people; DROP TABLE people",
            label="person",
            entity="person",
            actor="ada",
            slug="ada",
            new_status="left",
            statuses=("active", "left"),
            allowed={"active": frozenset({"left"})},
        )
