from datetime import date

from helpers import make_risk
from rookery.risk_reports import due_risks, risk_summary
from rookery.store import Store


def test_due_risks_and_summary(store: Store) -> None:
    make_risk(store)
    make_risk(
        store, title="Chemical Store", likelihood=5, severity=5, review_due_on=date(2026, 12, 15)
    )
    rows = due_risks(store, as_of=date(2026, 7, 1), within_days=30)
    assert [(row.slug, row.risk_band, row.review_state) for row in rows] == [
        ("raptor-handling", "high", "due-soon")
    ]
    summary = risk_summary(store, as_of=date(2026, 7, 16))
    assert summary == {
        "assessments": 2,
        "overdue": 1,
        "due_soon": 0,
        "low": 0,
        "medium": 0,
        "high": 1,
        "extreme": 1,
    }
