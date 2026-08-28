"""Work orders: creation rules, assignees, and lifecycle."""

from __future__ import annotations

from datetime import date

import pytest

from helpers import make_enclosure, make_person
from rookery.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    PermissionRuleError,
    StateTransitionError,
)
from rookery.maintenance import (
    WorkOrder,
    create_work_order,
    get_work_order,
    list_work_orders,
    transition_work_order,
)
from rookery.people import change_person_status
from rookery.store import Store

DUE = date(2026, 12, 30)


def _order(
    store: Store,
    *,
    enclosure_slug: str = "north-aviary",
    priority: str = "normal",
    assignee_slug: str | None = None,
) -> WorkOrder:
    return create_work_order(
        store,
        actor="ada",
        code="wo-001",
        enclosure_slug=enclosure_slug,
        title="Repair mesh",
        due_on=DUE,
        priority=priority,
        assignee_slug=assignee_slug,
    )


def test_create_and_get_work_order(store: Store) -> None:
    make_enclosure(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    order = _order(store, priority="critical", assignee_slug="ken-keeper")
    assert order.status == "open"
    assert order.enclosure_slug == "north-aviary"
    assert order.assignee_slug == "ken-keeper"
    assert get_work_order(store, "wo-001").title == "Repair mesh"
    with pytest.raises(ConflictError, match="already exists"):
        _order(store)


def test_create_refuses_unknowns_and_inactive_assignee(store: Store) -> None:
    make_enclosure(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    with pytest.raises(NotFoundError, match="enclosure"):
        _order(store, enclosure_slug="missing")
    with pytest.raises(InvalidInputError, match="priority"):
        _order(store, priority="urgent")
    change_person_status(store, actor="ada", slug="ken-keeper", new_status="on-leave")
    with pytest.raises(PermissionRuleError, match="assignee"):
        _order(store, assignee_slug="ken-keeper")
    with pytest.raises(NotFoundError, match="work order"):
        get_work_order(store, "wo-404")


def test_list_orders_by_priority_then_due(store: Store) -> None:
    make_enclosure(store)
    _order(store, priority="low")
    create_work_order(
        store,
        actor="ada",
        code="wo-002",
        enclosure_slug="north-aviary",
        title="Fix latch",
        due_on=date(2027, 1, 5),
        priority="critical",
    )
    assert [order.code for order in list_work_orders(store)] == ["wo-002", "wo-001"]
    assert [o.code for o in list_work_orders(store, priority="low")] == ["wo-001"]
    assert list_work_orders(store, status="done") == []
    with pytest.raises(InvalidInputError, match="status"):
        list_work_orders(store, status="pending")


def test_work_order_lifecycle(store: Store) -> None:
    make_enclosure(store)
    _order(store)
    started = transition_work_order(store, actor="ada", code="wo-001", new_status="in-progress")
    assert started.status == "in-progress"
    with pytest.raises(ConflictError, match="reason"):
        transition_work_order(store, actor="ada", code="wo-001", new_status="cancelled")
    done = transition_work_order(store, actor="ada", code="wo-001", new_status="done")
    assert done.completed_at is not None
    with pytest.raises(StateTransitionError, match="cannot move from done"):
        transition_work_order(store, actor="ada", code="wo-001", new_status="open")
