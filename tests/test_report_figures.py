"""Report figure recording."""

import pytest

from helpers_reporting import make_pack
from rookery.errors import ConflictError
from rookery.report_figures import list_figures, record_figure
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
