from datetime import date

import pytest

from helpers_habitat import make_trap
from rookery.camera_traps import change_trap_status, list_traps, record_battery
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.store import Store


def test_trap_deploy_store_redeploy(store: Store) -> None:
    trap = make_trap(store)
    assert trap.slug == "pond-cam-one" and trap.zone_slug == "north-pond"
    stored = change_trap_status(store, actor="ada", slug=trap.slug, new_status="stored")
    assert stored.status == "stored" and stored.deployed_on is None
    redeployed = change_trap_status(
        store, actor="ada", slug=trap.slug, new_status="deployed", on=date(2026, 7, 1)
    )
    assert redeployed.deployed_on == "2026-07-01"
    assert (
        record_battery(store, actor="ada", slug=trap.slug, battery_percent=55).battery_percent == 55
    )
    assert [row.slug for row in list_traps(store, status="deployed")] == ["pond-cam-one"]


def test_trap_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="battery_percent"):
        make_trap(store, battery_percent=101)
    trap = make_trap(store)
    with pytest.raises(InvalidInputError, match="only deploying"):
        change_trap_status(
            store, actor="ada", slug=trap.slug, new_status="stored", on=date(2026, 7, 1)
        )
    change_trap_status(store, actor="ada", slug=trap.slug, new_status="stored")
    with pytest.raises(InvalidInputError, match="deployment date"):
        change_trap_status(store, actor="ada", slug=trap.slug, new_status="deployed")
    change_trap_status(store, actor="ada", slug=trap.slug, new_status="retired")
    with pytest.raises(StateTransitionError, match="retired"):
        record_battery(store, actor="ada", slug=trap.slug, battery_percent=10)
