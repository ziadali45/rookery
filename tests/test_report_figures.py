"""Report figure recording."""

from datetime import date

import pytest

from helpers_reporting import make_pack
from rookery.errors import ConflictError, StateTransitionError
from rookery.report_figures import list_figures, record_figure, verify_figure
from rookery.store import Store


def test_record_figure_with_source(store: Store) -> None:
    pack = make_pack(store)
    figure = record_figure(
        store,
        actor="ada",
        pack_slug=pack.slug,
        label="patients released",
        value=128,
        unit="count",
        source="patient register",
    )
    assert figure.value == 128 and figure.verified_by == ""
    assert [row.label for row in list_figures(store, pack_slug=pack.slug)] == ["patients released"]
    with pytest.raises(ConflictError):
        record_figure(
            store,
            actor="ada",
            pack_slug=pack.slug,
            label="patients released",
            value=129,
            unit="count",
            source="patient register",
        )


def test_verify_figure_once(store: Store) -> None:
    pack = make_pack(store)
    figure = record_figure(
        store,
        actor="ada",
        pack_slug=pack.slug,
        label="income",
        value=500,
        unit="cents",
        source="ledger",
    )
    verified = verify_figure(store, actor="bea", figure_id=figure.id, verified_on=date(2027, 1, 10))
    assert verified.verified_by == "bea" and verified.verified_on == "2027-01-10"
    with pytest.raises(StateTransitionError, match="already verified"):
        verify_figure(store, actor="cy", figure_id=figure.id, verified_on=date(2027, 1, 11))
