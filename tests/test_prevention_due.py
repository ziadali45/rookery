from datetime import date, datetime, timezone

from helpers import clinical_store
from rookery.administrations import administer_prevention
from rookery.prevention_due import list_prevention_due
from rookery.prevention_rules import create_prevention_rule
from rookery.store import Store


def seeded() -> tuple[Store, int]:
    store = clinical_store()
    rule = create_prevention_rule(
        store,
        actor="ada",
        species_slug="red-kite",
        kind="deworming",
        product_name="Fenbendazole",
        interval_days=30,
        grace_days=7,
    )
    return store, rule.id


def test_first_dose_due_from_admission() -> None:
    store, _rule_id = seeded()
    assert list_prevention_due(store, as_of=date(2027, 1, 10)) == []
    due = list_prevention_due(store, as_of=date(2027, 1, 20))
    assert [(item.status, item.due_on) for item in due] == [("due", "2027-01-19")]
    overdue = list_prevention_due(store, as_of=date(2027, 2, 1))
    assert [(item.status, item.days_overdue) for item in overdue] == [("overdue", 13)]


def test_dose_moves_next_due_date() -> None:
    store, rule_id = seeded()
    administer_prevention(
        store,
        actor="ada",
        patient_code="kite-001",
        kind="deworming",
        product_name="Fenbendazole",
        administered_on=date(2027, 1, 19),
        administered_by_slug="vera-vet",
        rule_id=rule_id,
        now=datetime(2027, 1, 20, tzinfo=timezone.utc),
    )
    assert list_prevention_due(store, as_of=date(2027, 2, 1)) == []
    scheduled = list_prevention_due(store, as_of=date(2027, 2, 1), include_scheduled=True)
    assert [(item.status, item.due_on, item.last_given_on) for item in scheduled] == [
        ("scheduled", "2027-02-18", "2027-01-19")
    ]
