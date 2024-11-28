from datetime import date

from helpers_funding import SLUG, make_grant
from rookery.grant_deadlines import add_deadline, overdue_deadlines, submit_deadline
from rookery.store import Store


def test_overdue_deadlines_derived(store: Store) -> None:
    make_grant(store)
    add_deadline(store, actor="ada", grant_slug=SLUG, label="Interim", due_on=date(2027, 6, 30))
    add_deadline(store, actor="ada", grant_slug=SLUG, label="Final", due_on=date(2028, 1, 31))
    rows = overdue_deadlines(store, as_of=date(2027, 7, 10))
    assert [(r.label, r.days_overdue) for r in rows] == [("Interim", 10)]
    submit_deadline(
        store, actor="ada", grant_slug=SLUG, label="Interim", submitted_on=date(2027, 7, 10)
    )
    assert overdue_deadlines(store, as_of=date(2027, 7, 10)) == []
