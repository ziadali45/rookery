from datetime import date

from helpers import make_risk
from rookery.risk_reviews import list_reviews, review_risk
from rookery.store import Store


def test_review_rescores_and_extends(store: Store) -> None:
    make_risk(store)
    risk = review_risk(
        store,
        actor="ada",
        slug="raptor-handling",
        reviewer_slug="kim-keeper",
        reviewed_on=date(2026, 7, 10),
        likelihood=2,
        severity=4,
        next_review_due_on=date(2027, 1, 10),
        notes="controls working",
    )
    assert (risk.status, risk.risk_score, risk.review_due_on) == ("reviewed", 8, "2027-01-10")
    rows = list_reviews(store, "raptor-handling")
    assert [(row.reviewer_slug, row.notes) for row in rows] == [("kim-keeper", "controls working")]
