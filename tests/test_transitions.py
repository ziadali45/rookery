"""Shared state-machine refusal: no-op and undeclared moves."""

from __future__ import annotations

import pytest

from rookery.errors import StateTransitionError
from rookery.transitions import require_transition

ALLOWED = {"open": frozenset({"done", "cancelled"}), "done": frozenset()}


def test_declared_transition_passes() -> None:
    require_transition(
        label="work order", key=7, current="open", new_status="done", allowed=ALLOWED
    )


def test_noop_and_undeclared_moves_refused() -> None:
    with pytest.raises(StateTransitionError, match="work order 7 is already open"):
        require_transition(
            label="work order", key=7, current="open", new_status="open", allowed=ALLOWED
        )
    with pytest.raises(StateTransitionError, match="cannot move from done to open"):
        require_transition(
            label="work order", key=7, current="done", new_status="open", allowed=ALLOWED
        )
