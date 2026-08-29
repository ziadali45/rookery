"""One home for state-machine transition refusal.

Every entity with a status lifecycle refuses the same two moves the
same way: staying put, and jumping outside its declared transition
table. The tables stay with their domains; the refusal lives here so
the wording and error type never drift between modules.
"""

from __future__ import annotations

from collections.abc import Mapping

from rookery.errors import StateTransitionError


def require_transition(
    *,
    label: str,
    key: str | int,
    current: str,
    new_status: str,
    allowed: Mapping[str, frozenset[str]],
) -> None:
    """Refuse a no-op or undeclared transition for ``label key``."""
    if new_status == current:
        raise StateTransitionError(f"{label} {key} is already {new_status}")
    if new_status not in allowed[current]:
        raise StateTransitionError(f"{label} {key} cannot move from {current} to {new_status}")
