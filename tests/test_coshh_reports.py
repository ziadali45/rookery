from datetime import date

from helpers import make_coshh
from rookery.coshh_reports import coshh_summary, due_substances
from rookery.store import Store


def test_due_substances_and_summary(store: Store) -> None:
    make_coshh(store)
    make_coshh(
        store,
        name="Bleach",
        stock_item_slug=None,
        safety_data_sheet="",
        review_due_on=date(2026, 6, 1),
    )
    rows = due_substances(store, as_of=date(2026, 5, 15), within_days=30)
    assert [(row.slug, row.review_state) for row in rows] == [("bleach", "due-soon")]
    summary = coshh_summary(store, as_of=date(2026, 6, 2))
    assert summary["substances"] == 2
    assert summary["unlinked"] == 1
    assert summary["missing_sds"] == 1
    assert summary["overdue"] == 1
