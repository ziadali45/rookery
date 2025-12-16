from datetime import date, datetime, timezone

import pytest

from helpers import make_person
from rookery.drills import drill_currency, list_drills, record_drill
from rookery.errors import ConflictError, InvalidInputError
from rookery.store import Store

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


def seed(store: Store) -> None:
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")


def drill(store: Store, **overrides: object) -> object:
    values: dict[str, object] = {
        "actor": "ada",
        "code": "drill-001",
        "kind": "fire",
        "held_on": date(2026, 5, 1),
        "participants": 12,
        "duration_minutes": 18,
        "outcome": "pass",
        "lead_slug": "kim-keeper",
        "now": NOW,
    }
    values.update(overrides)
    return record_drill(store, **values)  # type: ignore[arg-type]


def test_record_and_currency(store: Store) -> None:
    seed(store)
    row = drill(store)
    assert row.lead_slug == "kim-keeper"  # type: ignore[attr-defined]
    assert [item.code for item in list_drills(store, kind="fire")] == ["drill-001"]
    currency = {item.kind: item for item in drill_currency(store, as_of=date(2026, 6, 1))}
    assert currency["fire"].state == "current"
    assert currency["fire"].next_due_on == "2026-10-28"
    assert currency["evacuation"].state == "never"
    late = {item.kind: item for item in drill_currency(store, as_of=date(2026, 11, 1))}
    assert late["fire"].state == "overdue"
    soon = {item.kind: item for item in drill_currency(store, as_of=date(2026, 10, 15))}
    assert soon["fire"].state == "due-soon"


def test_drill_refusals(store: Store) -> None:
    seed(store)
    drill(store)
    with pytest.raises(ConflictError, match="drill"):
        drill(store)
    with pytest.raises(InvalidInputError, match="future"):
        drill(store, code="drill-002", held_on=date(2026, 7, 1))
    with pytest.raises(InvalidInputError, match="participants"):
        drill(store, code="drill-003", participants=0)
    with pytest.raises(InvalidInputError, match="duration_minutes"):
        drill(store, code="drill-004", duration_minutes=0)
    with pytest.raises(InvalidInputError, match="kind"):
        drill(store, code="drill-005", kind="flood")
    with pytest.raises(InvalidInputError, match="outcome"):
        drill(store, code="drill-006", outcome="great")
    assert list_drills(store, kind="first-aid") == []
